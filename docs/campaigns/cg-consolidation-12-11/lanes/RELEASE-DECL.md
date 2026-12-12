# Lane RELEASE-DECL — campaign cg-consolidation-12-11

CTO session_017xwbxvJ7QdzetnFhzKPGCJ; master M-ASN-CG-296. Release prep only: NO cut, tag or
dispatch. Follows the release blockers 1–3 recorded by CG-RELEASE-READINESS (#2069,
`docs/campaigns/cg-consolidation-12-11/CG-RELEASE-READINESS.md`).

## Spec (as assigned)

1. Add `.l9/release.json` (schema `l9.release/v1`) using the EXISTING schema from
   `l9-ci-core/tools/l9_release` (read-only): adapter `python-uv`, version_authority
   `pyproject.toml`, changelog `CHANGELOG.md`, `major_tag`.
2. Bring `pyproject.toml`'s version to the current tag line (3.1.1) and add a CHANGELOG
   section `## [NEXT] - unreleased`; the number stays a placeholder (the operator picks
   v4.0.0 or v3.2.0). Seed it from #2069's grouped changelog.
3. Run `l9 release` in plan mode and with `DRY_RUN=1` only, never `DISPATCH`. Record whether the
   Core pin `c11817bc` (`ops/config/release-core.json`) carries the current engine, with the
   output as evidence.

## What changed (after the CTO ruling)

CTO ruling on RELEASE-DECL: no `ALLOW-ROOT-DELETION` marker (rule 00-global forbids inventing
one); any root-file edit that needs a deletion stays out; the release pause (M-DIR-ALL-306)
holds. `pyproject.toml` is `additive_only` (`ops/config/root-file-protection.json`), and its
version is one `version = "…"` line that TOML does not let a second line override, so the
version change cannot be made additively. It is held out, and with it `.l9/release.json` (see
Decisions: the declaration must not land without the version).

| File | In this PR |
|---|---|
| `CHANGELOG.md` | `## [NEXT] - unreleased` above the existing `[Unreleased]`, seeded from #2069 (managed file, additive) |
| this lane doc | spec, evidence, pin verdict, and the held declaration below |

### Held out, ready to land together at the cut

Proven in this lane (commit `15b3c6f7`, then removed again in this PR's next commit): both edits
were made, `uv lock --check` passed, and the engine's `plan` read them correctly (evidence below).

- `.l9/release.json` (new):
  `{"schema": "l9.release/v1", "adapter": "python-uv", "version_authority": "pyproject.toml", "changelog": "CHANGELOG.md", "major_tag": false}`
  — every field the closed schema (`tools/l9_release/release.schema.json`) requires, nothing else.
- `pyproject.toml` `[project] version`: `2.0.0` → the release version (or `3.1.1` for a no-op
  declaration), with `uv.lock`'s virtual root `version` to match. This needs the operator's
  `ALLOW-ROOT-DELETION` justification and CODEOWNERS approval, because `pyproject.toml` is
  additive-only; an agent may not write that marker.

## Decisions

- **`major_tag: false`.** Cursor-Governance has never kept a moving `vMAJOR` tag (`v3.0.0`,
  `v3.1.0`, `v3.1.1` only). Turning it on adds a force-with-lease tag move to every release; that
  is the operator's call, and a one-field change later.
- **Version 3.1.1, not the next number (held with the declaration).** At 3.1.1 the engine finds `v3.1.1` already tagged at
  `d6bc3163` and plans nothing ("this push is not a new release"). This is required, not cosmetic:
  once `.l9/release.json` is on main, Core's daily release runner plans this repository every day
  (`docs/RELEASING.md` §4), and at `2.0.0` the plan is refused (a version must exceed every
  existing `vX.Y.Z` tag), which fails the runner's whole daily run. The declaration must not land
  without the version line.
- **`[NEXT]` heading.** The engine needs a dated `## X.Y.Z - YYYY-MM-DD` section only when work is
  pending; at 3.1.1 none is. At the cut the operator renames `[NEXT]` to the dated form and sets
  `pyproject.toml` to the same number in one PR; the runner then releases it on its next daily run
  (or at once with `l9 release DISPATCH=1`, which this lane never runs).

## Evidence (item 3)

`l9 release` (plan), at commit `15b3c6f7`, Core `c11817bc2113`:

```json
{
  "advance_major": "false",
  "commit": "15b3c6f749da941c9b147b249eae897e672c0404",
  "create_release": "false",
  "create_tag": "false",
  "exact_tag": "v3.1.1",
  "is_release_commit": "false",
  "major_tag": "",
  "major_verdict": "hold",
  "previous_major_sha": "",
  "reason": "v3.1.1 already exists at d6bc3163c05d1f889b5627af69856a07f8cdde3b; this push is not a new release",
  "upload_assets": "false",
  "version": "3.1.1",
  "work_pending": "false"
}
```

The engine at the pin fetched, read the new declaration, validated it, resolved the version from
`pyproject.toml` and decided correctly: nothing to release.

`l9 release DRY_RUN=1` (same commit and pin): `plan` as above, then `build --phases run`, which
**refused** (front door exit 2):

```text
l9-release: refused: make-v1 phase test failed (2): UV: cached locked environment
[runner] ERROR: timed out after 1800s: ['…/scratch/phases/.venv/bin/python', '-m', 'pytest',
  '--import-mode=importlib', '.', '--ignore=environment/agents/generated-data/tests', '--tb=short', '-q']
make: *** [ops/make/quality.mk:99: pytest-suites] Error 124
```

So the engine and the declaration work, and the build stage reaches the repository's own make-v1
phases, but **the `test` phase (the whole pytest catalogue, ~15k tests) does not finish inside
`pytest-suites`' own 1800s timeout** in this container (`setup`, `validate` and `check` passed).
Core's release runner runs the same `build --phases run` before every publish (`docs/RELEASING.md`
§4), so this is a **release blocker**: the cut cannot build until the suite fits its timeout on
Core's runner (raise or split the `pytest-suites` bound, or run the phase sharded). Whether it
also times out on Core's GitHub-hosted runner is UNKNOWN here; CI's PR-time `test-fast` subset
alone took ~13 minutes on GitHub (#2041's Analyze run). Nothing in this lane changes the test
phase; it is recorded for the operator's cut checklist.

### Pin verdict

**`c11817bc` carries the current engine for everything this front door runs.** Between the pin
and l9-ci-core `main` (`5eb99b24`, 34 commits later), `tools/l9_release/` changed in exactly one
commit, `56e9c49` "release runner: registry-free organization discovery (REL-REGISTRY-FREE)
(#544)", and only in `tools/l9_release/runner.py`: discovery for Core's reusable release-runner
workflow (a new `organization` mode; `registry` stays the default). `plan`, `build`, `publish`
and `verify` are byte-for-byte the same. The runner itself runs at the commit the factory's
`release-schedule.yml` pins, not at this repository's pin, so no re-pin is needed for this lane.
Re-pin only if Cursor-Governance's front door should run the runner's discovery locally.

## Not done here

- No tag, release or dispatch.
- Whether Cursor-Governance is a `lifecycle: current` member of the `.github` repository registry
  (what `registry`-mode discovery reads) was not checked; it decides whether the daily runner
  picks this repository up without dispatch.
