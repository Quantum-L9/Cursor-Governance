# Lane E1: On-demand cross-repo proof run (spec only; built in Constellation.Gate)

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `E1` (CROSS_REPO_PROOF_RUN). Assigned by CTO ASSIGN
  E1-SPEC, 2026-12-01.
- This document is the **spec**. It is written in `Quantum-L9/Cursor-Governance` (this file only) and
  changes no code in any repository.
- **Builder:** the Constellation.Gate CTO, in `Quantum-L9/Constellation.Gate`. The builder owns every
  path, file name and job name inside that repository. This spec names none of them, because this
  session cannot read Constellation.Gate (REST 403, "not enabled for this session":
  [`SOURCE_EVIDENCE.md`](../SOURCE_EVIDENCE.md) lines 5-6).
- Spec base: Cursor-Governance `main` @ `5ef08c93bac3e33fc5d5814487f1ef310d9b8bea`.

## OBJECTIVE

Today, proof that EIE, CEG, Gate and Gate_SDK work together at a given combination of commits comes
from Gate's scheduled lanes, or from a CTO who runs the seam rail by hand and quotes the result in a
ready line (for example "seam rail 24/24 on combined revision 5b47d9f",
[`MASTER_LEDGER.md`](../../../last-mile-11-30-26/MASTER_LEDGER.md) line 173). Nobody else can check
that claim: it names no run, artifact or digest, and nothing says when it stops being true.

E1 adds one on-demand workflow. It proves an exact four-SHA combination and publishes a verifiable,
secret-scanned evidence bundle. A ready line then cites that run and digest, and any reader can
decide mechanically whether the citation is valid and current.

## EVIDENCE

Status labels: **READ** means this session read it, with the file and line. **REPORTED** means the
CTO's brief reported it, and **the Gate CTO must verify it** before building on it. This session
read nothing about Gate's harness.

| # | Fact | Status |
|---|---|---|
| E-1 | Gate has a "live seam rail" that found a real cross-repo defect: EIE read `entities[i].entity_id`, while CEG returns `entities[i].entity_health.entity_id`. | READ: [`MASTER_LEDGER.md`](../../../last-mile-11-30-26/MASTER_LEDGER.md) line 152 |
| E-2 | A ready line quoted "seam rail 24/24 on combined revision 5b47d9f" with no run id or artifact. | READ: same file, line 173 |
| E-3 | The two-writer behaviour under test is frozen as contract v1 + A1.1 (+ A2, A3 from CEG). The deployment selects writers with `SYNC_WRITER_NODE_PROVENANCE`; CEG gates writer-scoped delete with flag `sync_writer_scoped_line_delete_enabled`. | READ: [`TWO_WRITER_CONTRACT_v1_A1.1.md`](../../../last-mile-11-30-26/contracts/TWO_WRITER_CONTRACT_v1_A1.1.md) lines 3-12 |
| E-4 | The rail uses CEG `tests/fixtures/test_only_packs` (DGR6). | READ: [`MASTER_LEDGER.md`](../../../last-mile-11-30-26/MASTER_LEDGER.md) line 178 |
| E-5 | Gate's nightly includes a lane "4i" whose harness was introduced by Constellation.Gate PR #94. | REPORTED: to verify by the Gate CTO |
| E-6 | That 4i harness runs a docker rail and the seam rail, and can run the seam in a `default` and a `two-writer` configuration. | REPORTED: to verify by the Gate CTO |
| E-7 | The 4i lane already reads EIE, CEG and Gate_SDK with an existing secret, `L9_GITHUB_READ_TOKEN`. | REPORTED: to verify by the Gate CTO |
| E-8 | Gate_SDK archive URLs answered 403 at one point; the workaround was pinning `git+https://…@<sha>`. | READ: [`CAMPAIGN.md`](../CAMPAIGN.md) line 67 (T12) |

If E-5, E-6 or E-7 turns out to be false, the Gate CTO writes a CTO-QUESTION before building. They
must not fork a new harness or add a secret to work around it.

## WHAT THE GATE CTO BUILDS

One `workflow_dispatch` workflow in `Quantum-L9/Constellation.Gate`. It:

1. takes the four SHAs of the inputs contract (§1), and nothing that can stand in for them;
2. checks out each repository at exactly its SHA and proves the checkout (`git rev-parse HEAD`
   equals the input);
3. runs the docker rail, then the seam rail in **both** configurations, `default` and `two-writer`.
   It does this by **calling the existing 4i harness** (E-5) through whatever 4i exposes: a reusable
   workflow, a composite action or the same entry-point script. It never copies the harness;
4. secret-scans the rail logs and reports, then writes the verdict (§2, carrying that scan's
   result) and the bundle manifest (§2a), scans those two files as well, and uploads the bundle as
   an artifact only when every scan is clean (§2a gives the order); the job summary states
   `overall` whether or not an artifact is uploaded;
5. uses no secret other than `GITHUB_TOKEN` and `L9_GITHUB_READ_TOKEN` (E-7). Any other credential is
   first checked against the existing org secrets. Needing a new secret is a CTO-QUESTION, never a
   quiet addition.

`permissions:` stays at least privilege: `contents: read`, plus whatever artifact upload needs. The
run has no write access to any repository and creates no PR, comment, status or check.

## (1) INPUTS CONTRACT

| Input | Required | Form | Meaning |
|---|---|---|---|
| `eie_sha` | yes | 40 lowercase hex | `Quantum-L9/Enrichment.Inference.Engine` commit |
| `ceg_sha` | yes | 40 lowercase hex | `Quantum-L9/Cognitive.Engine.Graphs` commit |
| `gate_sha` | yes | 40 lowercase hex | `Quantum-L9/Constellation.Gate` commit whose product code (not the workflow) is under test |
| `gate_sdk_sha` | yes | 40 lowercase hex | `Quantum-L9/Gate_SDK` commit |
| `pr_under_test` | no | `<owner>/<repo>#<n>` | The PR whose head this run is meant to prove. It is recorded in the manifest and never changes what runs. |

Rules:

- A branch name, tag, short SHA, uppercase hex or empty value is **refused before any rail runs**,
  and the run ends `error` with a reason. Nothing is resolved from a ref.
- A SHA that does not exist in its repository is refused the same way.
- The workflow file itself runs from Gate's default branch, and the manifest records `workflow_sha`.
  Product code under test comes from `gate_sha`, not from the workflow's ref. A dispatch from any
  other ref is refused, so a branch cannot redefine what "proof" means.
- Gate_SDK is fetched by commit (E-8), never by a moving archive URL.

## (2) VERDICT SCHEMA

The run writes `verdict.json` (schema id `l9.cross-repo-proof.verdict/v1`) into the bundle:

```json
{
  "schema": "l9.cross-repo-proof.verdict/v1",
  "run": {
    "repository": "Quantum-L9/Constellation.Gate",
    "run_id": 0,
    "run_attempt": 1,
    "workflow_path": "<as built>",
    "workflow_sha": "<40 hex>",
    "started_at": "<RFC3339 UTC>",
    "completed_at": "<RFC3339 UTC>"
  },
  "shas": {
    "eie": "<40 hex>",
    "ceg": "<40 hex>",
    "gate": "<40 hex>",
    "gate_sdk": "<40 hex>"
  },
  "pr_under_test": "<owner>/<repo>#<n> or null",
  "docker_rail": { "verdict": "pass|fail|error", "reason": null },
  "seams": [
    { "config": "default",    "verdict": "pass|fail|error", "passed": 0, "failed": 0, "total": 0, "reason": null },
    { "config": "two-writer", "verdict": "pass|fail|error", "passed": 0, "failed": 0, "total": 0, "reason": null }
  ],
  "secret_scan": { "tool": "<name>", "version": "<version>", "findings": 0, "verdict": "clean|dirty|error" },
  "overall": "pass|fail|error"
}
```

Semantics:

- `overall` is `pass` only when all of these hold: `docker_rail.verdict` is `pass`, **both**
  `seams[].verdict` are `pass` with `failed == 0` and `total > 0`, and `secret_scan.verdict` is
  `clean`. A seam with `total == 0` is `error`, never `pass`. Anything missing, skipped or
  unreadable makes `overall` `error`. Unknown never passes.
- `seams` always has exactly two entries, `default` and `two-writer`, in that order. A run cannot
  report one configuration and imply the other.
- `fail` means a rail ran and an assertion failed. `error` means it could not reach a verdict: bad
  input, or a checkout, harness or infrastructure failure.
- The verdict carries the per-seam results, the SHAs and the run id. The bundle digest (§2a) is not
  a field of `verdict.json`, because the digest covers `verdict.json`. It is published beside the
  bundle in `digest.txt` and in the job summary.

### (2a) Bundle and digest

The bundle is one artifact, named `cross-repo-proof-<run_id>-<run_attempt>`, containing:

- `manifest.json` (`schema: "l9.cross-repo-proof.manifest/v1"`), holding: the `run` and `shas`
  objects exactly as in `verdict.json`, `pr_under_test`, and `files[]` = `{path, sha256, bytes}`
  for every other bundled file, sorted by `path`;
- `verdict.json`;
- the rail logs and reports the harness already produces (as built);
- `digest.txt`, which is not listed in `files[]` and not hashed.

**`bundle_digest` is the `sha256` of `manifest.json` serialized as canonical JSON**: UTF-8, keys
sorted, no insignificant whitespace. The manifest names every file's hash, so one digest binds the
whole bundle without depending on a non-deterministic archive format. The run writes
`sha256:<hex>` to `digest.txt` and to the job summary.

**Secret scan:** every bundled file is scanned before upload with a scanner the org already runs.
gitleaks is in Cursor-Governance's gate; the Gate CTO states which scanner Gate uses. Because the
verdict records the scan and the manifest hashes the verdict, the order is fixed:

1. scan the rail logs and reports (every bundled file except `verdict.json`, `manifest.json` and
   `digest.txt`); that scan's result is `secret_scan` in `verdict.json`;
2. write `verdict.json`, then `manifest.json`, then compute the digest;
3. scan `verdict.json` and `manifest.json`. They are not rewritten afterwards, so a finding or error
   here does not change `secret_scan`: it stops the upload, the unpublished bundle is discarded, and
   the run's final `overall` is `error`;
4. upload only when both scans are clean.

A finding or a scanner error in either scan means **no artifact is uploaded**, no digest is
published, and `overall` is `error`. A redacted bundle is never published as a pass.

**Job summary:** every run, with or without an artifact, writes to the job summary its final
`overall`, `secret_scan.verdict` (`dirty` or `error` when the second scan stopped the upload) and
the finding count, never a finding's text, plus the digest when an artifact was uploaded. The
summary is how a run that published nothing is still observable.

## (3) HOW A READY LINE CITES A RUN

```
proof=Quantum-L9/Constellation.Gate/actions/runs/<run_id>@sha256:<bundle digest hex>
```

The ready line also states the four SHAs it claims, with the verdict's keys:

```
ready <owner>/<repo>#<n> <head sha> proof=Quantum-L9/Constellation.Gate/actions/runs/<run_id>@sha256:<hex> shas=eie:<sha>,ceg:<sha>,gate:<sha>,gate_sdk:<sha>
```

A citation is **valid** only when all of the following hold:

1. the run exists, was a `workflow_dispatch` of the declared workflow path on Gate's default branch,
   and completed;
2. its artifact downloads, the recomputed canonical `sha256` of `manifest.json` equals the cited
   digest, and every file's `sha256` matches the manifest;
3. `verdict.json` has `overall == "pass"`, and its `run` and `shas` equal the manifest's;
4. the manifest's `shas` equal the `shas=` the ready line claims, key for key;
5. it is not stale (§4).

A ready line without `proof=`, or whose citation fails any check, carries no cross-repo proof. That
is all it means: it neither blocks nor grants anything by itself (§6).

## (4) STALENESS

A cited run is **stale** when **any** of its four SHAs differs from the commit under test for that
repository:

- For the repository of the PR under test, the commit under test is that PR's **current** head SHA
  at the moment the citation is checked. Any push to that PR makes every earlier proof stale.
- For each other repository, the commit under test is the SHA the ready line claims for it (a merged
  `main` tip or another PR's head). If that PR's head moves, or the claim names a different commit,
  the proof is stale.

A stale run is not partially valid. There is no tolerance window and no "same tree" exception, and a
proof does not carry over across a rebase or across merging the base into the head. The fix is a new
dispatch at the new SHAs. Run age alone does not make a run stale; a changed SHA does.

## (5) ACCEPTANCE TESTS THE GATE CTO MUST SHIP

Each test lives in Constellation.Gate's own suite (paths as built) and runs in Gate's PR CI, except
A13.

| # | Test | Passes when |
|---|---|---|
| A1 | Input validation | For each of the four inputs, a short SHA, branch name, tag, uppercase hex or empty value is refused before any rail step, and the verdict is `error` with a reason. A well-formed SHA is accepted. |
| A2 | Nonexistent SHA | A well-formed SHA absent from its repository is refused before any rail step. |
| A3 | Checkout proof | The manifest's `shas` equal the inputs and equal `git rev-parse HEAD` of each checkout. |
| A4 | Verdict truth table | Over fixture results, `overall` is not `pass` whenever the docker rail or either seam is `fail` or `error`, a seam has `total == 0`, or the scan is not `clean`. Only all-pass yields `pass`. `seams` always holds exactly `default` then `two-writer`. |
| A5 | Schema | `verdict.json` and `manifest.json` validate against the two schemas above, committed in Gate as JSON Schema files. |
| A6 | Digest reproducibility | Recomputing the canonical `sha256` of `manifest.json` from the downloaded artifact equals `digest.txt` and the job summary, and every listed file's hash matches. Changing any byte of any bundled file breaks the check. |
| A7 | Secret scan blocks publication | In two cases, a known fake secret seeded in a rail log and one seeded in a verdict `reason`, the run produces no uploaded artifact and no digest, and the run's job summary states `overall: error`, `secret_scan: dirty` and a non-zero finding count, without the secret's value. |
| A8 | Harness reuse, not fork | The workflow invokes the 4i harness entry point (E-5). A structural check fails if the proof workflow carries its own copy of the rail logic instead of calling 4i. |
| A9 | No new secrets | A structural check fails if the workflow references any secret other than `GITHUB_TOKEN` and `L9_GITHUB_READ_TOKEN`. |
| A10 | Least privilege, no write | The workflow's `permissions:` grant no write scope beyond what artifact upload requires, and the workflow creates no PR, comment, status or check. |
| A11 | Default branch only | A dispatch from a non-default ref is refused. |
| A12 | Citation checker | A checker (in Gate, as built), given a citation and the live heads, returns `stale` when any one of the four SHAs differs, `invalid` when any of checks 1-4 in §3 fails (including a digest mismatch), and `valid` only otherwise. |
| A13 | Live proof (on demand, not PR CI) | One real dispatch at a known-good four-SHA combination ends `overall == "pass"`, and its citation verifies with A12's checker. The Gate CTO reports that citation in their ready line. |

## (6) NON-GOALS

- **No merge authority.** A passing proof run authorizes nothing. It is evidence, not a decision
  (L9-EVIDENCE-001), and merge authority is unchanged (CANONICAL_LAW §6.2.13-§6.2.16).
- **No gate change.** No required check, ruleset, merge gate or `make pr` stage, in Gate or any
  other repository, is added or changed to demand a proof citation. Making the citation required is
  a separate decision, and a CTO-QUESTION if anyone wants it.
- No change to Gate's nightly schedule or to the 4i lane's behaviour. E1 only calls it.
- No new secret, token or org setting (WHAT THE GATE CTO BUILDS, item 5).
- No change to the two-writer contract (E-3), and no seam configuration beyond `default` and
  `two-writer`.
- No deployment, release tag or C1 action. The run proves commits; it does not ship them.
- No code in Cursor-Governance. This lane writes this file only.

## WRITE PATHS (this lane)

- `docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/E1_CROSS_REPO_PROOF_RUN.md` (new)

## DONE (this lane)

- This file is published through `PR_REMEDIATE=0 make pr` as a docs-only PR, green, followed by
  `CTO-STATUS: ready-to-merge <pr> <head>`.

## DONE (build, owned by the Gate CTO and reported through their CTO)

- E-5, E-6 and E-7 verified, or raised as a CTO-QUESTION.
- The workflow and A1-A12 merged in Constellation.Gate. A13 run, with its citation reported in a
  ready line of the form in §3.
