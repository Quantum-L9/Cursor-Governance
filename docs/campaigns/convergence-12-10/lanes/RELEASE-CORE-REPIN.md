Brief-Kind: builder

# Lane RELEASE-CORE-REPIN — re-pin the `l9 release` front door to the Core engine revision the runner uses, 2026-12-11

Repository: Quantum-L9/Cursor-Governance. ARCHITECTURE FROZEN, NO PEC.

Authority: the founder directive "CENTRALIZED CAPABILITY ENROLLMENT" (07:2xZ) and the master's approval (07:21Z).
Cursor-Governance owns the release front door, and its defects are fixed first.

## Defect

`ops/config/release-core.json` pinned `Quantum-L9/l9-ci-core@e878e94b82e0b909eb7bcd210388abb53faee054`. The runner
uses a later engine: between the two revisions, `tools/l9_release` changed by +257/-36 and `release-runner.yml` by +4.
So `l9 release` and `DRY_RUN=1` planned and built locally with an older engine than the runner that `DISPATCH=1`
invokes.

## Change

The CTO relayed `RELEASE-CORE-REV c11817bc2113472037ee8c1716337f841f8f203f`, the revision the CI CTO, which owns the
release engine, names. It contains core#538 (a72ac314). Its `tools/l9_release/**` and `release-runner.yml` are
byte-identical to Core main 840f94d3, and T88 moves the l9-repo-template release schedule to the same revision.

- `ops/config/release-core.json`: `revision` is now `c11817bc2113472037ee8c1716337f841f8f203f`. No other field
  changed.
- `skills/l9-release-publication/SKILL.md:163`: the citation now reads `c11817bc`. I checked the cited lines at
  c11817bc in a read-only Core clone, and they are unchanged:
  - `.github/workflows/release-runner.yml:99` has `python-version: "3.12"`.
  - `release-runner.yml:171` has `python-version: "3.12.14"`, and the toolchain-lock comment is above it.
  - `pyproject.toml:5` has `requires-python = ">=3.12"`.
  - `tools/l9_release/__main__.py` is present.
- The tests have no hard-coded revision pin. `tests/ops/scripts/test_l9_release.py` builds its pin from a fixture Core
  checkout, and `tests/skills/l9_release_publication/test_release_publication.py:391-398` reads `revision[:8]` from
  `release-core.json` and requires it in the SKILL section. Both files therefore follow the new pin without edits.

## Verification

Plan (read-only), `make -C "$PWD" release WS="$PWD"`, exited 0:

```
l9 release: Quantum-L9/l9-ci-core@c11817bc2113 plan
l9-release: no .l9/release.json; this repository does not release
```

`make -C "$PWD" release WS="$PWD" DRY_RUN=1`:

```
l9 release: Quantum-L9/l9-ci-core@c11817bc2113 plan
l9-release: no .l9/release.json; this repository does not release
l9 release: Quantum-L9/l9-ci-core@c11817bc2113 build --out …/dist --scratch …/scratch --phases run
l9-release: no .l9/release.json; this repository does not release
l9-release: refused: no .l9/release.json
make: *** [ops/make/release.mk:19: release] Error 1
```

Both runs use the new engine revision, and both report that Cursor-Governance does not release, which is expected
because it is intentionally unenrolled. The DRY_RUN build stage refuses with exit 1. This is not caused by the re-pin:
a baseline DRY_RUN at the old pin (`e878e94b82e0`) printed the same refusal and also exited 1.

Tests: `pytest -q tests/ops/scripts/test_l9_release.py tests/skills/l9_release_publication/test_release_publication.py`
gave 68 passed.

`DISPATCH=1` was never run.

## WRITE PATHS

- `ops/config/release-core.json`
- `skills/l9-release-publication/SKILL.md` (only the revision citation line)
- `tests/ops/scripts/test_l9_release.py` and `tests/skills/l9_release_publication/test_release_publication.py`
  (revision pins only; none needed changing)
- `docs/campaigns/convergence-12-10/lanes/RELEASE-CORE-REPIN.md`
