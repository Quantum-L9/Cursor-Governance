---
name: Org authority closure
overview: "Close the remaining organization-authority gaps: owner admission and a verified signature, an honest campaign status, and consumer projections for CI governance defaults, surface autonomy, and community files. Write the plan pack to docs/campaigns/12-13-26 after approval."
todos:
  - id: write-plan-pack
    content: After approval, write the plan pack under docs/campaigns/12-13-26/org-authority-closure/.
    status: pending
  - id: freeze-evidence
    content: Freeze current SHAs, candidate digest, admission-trust state, and local consumer inventory.
    status: pending
  - id: admission-packet
    content: Prepare the .github owner admission packet and stop for the owner signature. Do not self-admit.
    status: pending
  - id: immutable-release
    content: Create and verify the immutable release only after admission verification succeeds.
    status: pending
  - id: rebind-consumer
    content: Rebind the Cursor consumer pin, validator, tests, and TRUST_MODEL boundaries after verification.
    status: pending
  - id: campaign-record
    content: Update the November campaign record from evidence and disposition D01 through D16.
    status: pending
  - id: ci-governance-projection
    content: Project or overlay the six Core CI governance defaults and keep Semgrep classification files local.
    status: pending
  - id: surface-profile-demotion
    content: Demote surface_profile.yaml from organization SSOT to a local operating binding.
    status: pending
  - id: community-projections
    content: Inherit CONTRIBUTING.md, project or retire local labels, and correct then project Copilot instructions.
    status: pending
  - id: enforcement-proof
    content: Record positive and negative enforcement evidence, leaving unproven live checks as NOT_PROVEN.
    status: pending
isProject: false
---

# Organization authority closure

## Current facts

Checked on `feat/l9-feedback-gateway` at `b325364ba`, with `origin/main` at `7234be316`. The working tree is dirty with unrelated campaign deletions. Execution starts from a clean worktree of fetched `origin/main`, not this branch.

Admission is still false for a real reason, and two GitHub states have moved since the local pin was written.

- [ORG_INVARIANTS.yaml](ORG_INVARIANTS.yaml) is `canonical: false` and pins candidate head `ec3f5c6734530a3a90438a80827ebd8edd876734`, payload `fdb3a6d45af46f237470671b57873557301f1261679d67c352cda5a81661b59c`, `admission: false`, `signature_status: UNKNOWN`.
- [governance/authority-bindings/org-invariants.yaml](governance/authority-bindings/org-invariants.yaml) records `release_pull_request: 270` and `release_status: BLOCKED`.
- [ops/scripts/validate_org_policy.py](ops/scripts/validate_org_policy.py) accepts the mirror only while the revision is that candidate head and `signature_status` stays `UNKNOWN`. A verified signature would currently fail the checker.
- `.github` pull request [269](https://github.com/Quantum-L9/.github/pull/269) is merged (`e4619ffb494723f25c72c7d878798383b9e86883`, merged by `cryptoxdog` on 2026-11-19). Pull request [270](https://github.com/Quantum-L9/.github/pull/270) is also merged (`659faa2c99b2f1806cd46fada455f616f2a7e66c`). `BLOCKED` is the unsigned-release record, not an open pull request.
- On `.github` `main` (`56e0bb2570e32f45c9df3828348212e1e48f4dcd`), `policies/ORG_INVARIANTS.yaml` still says the 4.1.0 file is a candidate and not an owner admission. `policies/DECISION_RECORD.md` says the same. `policies/admission-trust.yaml` has `keys: []`. `policies/ADMISSION.yaml` is absent. `policies/RELEASE_RECORD.md` is absent on `main`.
- `policies/verify_release.py` returns verified only when the signer ref is `refs/heads/main`, the Ed25519 signature matches a raw public key in `admission-trust.yaml`, and the signed commit is the immutable policy source, a strict ancestor of the later commit that carries `ADMISSION.yaml`. An empty trust file cannot verify. A Sigstore provenance attestation is not admission.
- [docs/campaigns/11-18-26/L9_Governance_Authority_Migration_Campaign_v1/CAMPAIGN.yaml](docs/campaigns/11-18-26/L9_Governance_Authority_Migration_Campaign_v1/CAMPAIGN.yaml) is still `execution_handoff_not_run`. Lanes A and B did publish and merge. The campaign file was never updated, and D01 through D16 were never closed.
- The November contract forbids agent self-admission. An agent may prepare the packet and must stop for the owner signature. Do not invent a key, and do not set `admission: true` before `verify_release.py` succeeds.

## What this plan will write

After approval, write the plan pack under [docs/campaigns/12-13-26/org-authority-closure/](docs/campaigns/12-13-26/org-authority-closure/):

- `PLAN.md` — this plan, expanded with the lane contracts below.
- `CAMPAIGN.yaml` — successor record that resumes `L9-ORG-AUTHORITY-CUTOVER-2026-11-18-v1` and does not claim it has run.
- `EVIDENCE.md` — one row per acceptance id, initially `NOT_PROVEN`.
- `lanes/` — one file per lane below.

Do not run `make campaign`. Do not mix this work onto `feat/l9-feedback-gateway`.

## Lane 0 — freeze evidence

Read-only. Record exact SHAs for Cursor-Governance `origin/main`, `.github` `main`, and `l9-ci-core` `main` (`afbaa1aab457683d71fa75f3dd9543b7eafaebed` at planning time; re-read at execution).

Record:

- merge commits and merge actors of `.github` #269 and #270
- whether `ec3f5c67` is an ancestor of the #269 merge commit, and the blob digest of `policies/ORG_INVARIANTS.yaml` at both commits
- `admission-trust.yaml` keys, absence of `ADMISSION.yaml`, and `verify_release.py` exit on current `main`
- open `.github` pull requests that touch `policies/`
- local consumers of `.github/governance/*`, `surface_profile.yaml`, `CONTRIBUTING.md`, `.github/labels.yml`, and `.github/copilot-instructions.md`

Stop if the candidate digest no longer matches `fdb3a6d4…`. A changed policy needs a new owner decision.

## Lane 1 — owner admission packet

Writable repository: `Quantum-L9/.github`, one worktree, authored by the activating session. Pool agents do not clone, branch, or push `.github`.

Prepare, and do not self-admit:

1. Confirm the admitted subject is the merged 4.1.0 policy, not a new rewrite, unless the digest check in lane 0 fails.
2. Write an owner decision packet that names the exact source commit to be signed, the policy path, the payload digest, the assertion-registry digest, and the schema digest. The signed commit must be the immutable policy source. `ADMISSION.yaml` is committed afterwards.
3. Leave `policies/admission-trust.yaml` empty until the owner supplies the raw Ed25519 public key. Do not add a test key.
4. Stop with `BLOCKED` and the minimum owner action: the owner places the public key, signs the named source commit, and authorizes that exact digest.
5. After the owner signature exists, add `policies/ADMISSION.yaml` in a later commit, then run `policies/verify_release.py`. Admission becomes true only when that verifier succeeds.
6. Publish with `PR_REMEDIATE=0 OPEN_PR=1 make -C "$HOME/.cursor-governance" pr WS="<worktree>"`. Do not merge. The owner merges.

If the signer or the public key is absent, record `BLOCKED` and continue the independent consumer lanes in preparatory mode. Do not publish an unsigned release and call it verified.

## Lane 2 — immutable release

Depends on a successful lane 1 verification. Same `.github` writer rule.

- Produce the release record required by `policies/POLICY_RELEASE.schema.yaml`: policy id and version, source commit, path, payload digest, schema digest, assertion-registry digest, owner authorization reference, and the signature and in-toto references the schema requires.
- Do not point the release at the commit that contains the release record itself.
- Verify from a consumer-readable immutable coordinate: signature, signer identity, subject match, and unchanged policy bytes.
- Keep the release `BLOCKED` if verification fails. Update the local `release_status` only from that result.
- Publish the release pull request stacked on the admission head. Do not merge.

## Lane 3 — rebind the Cursor consumer

Writable repository: Cursor-Governance. Prepare against the current candidate. Do not claim admission until lanes 1 and 2 verify.

After verification:

- Update [ORG_INVARIANTS.yaml](ORG_INVARIANTS.yaml) and [governance/authority-bindings/org-invariants.yaml](governance/authority-bindings/org-invariants.yaml) to the admitted source commit, the admission commit, the verified signature status, and the release identity. Keep `canonical: false`.
- Change [ops/scripts/validate_org_policy.py](ops/scripts/validate_org_policy.py) so a verified release is accepted only when the signature status matches the verifier result, and an unverified claim still fails. Keep the candidate pin behavior until verification exists.
- Update [tests/org_policy/test_validate_org_policy.py](tests/org_policy/test_validate_org_policy.py) for the verified case, a tampered digest, a mutable `main` ref, and an unknown critical assertion.
- Correct the repository-boundaries section of [governance/TRUST_MODEL.md](governance/TRUST_MODEL.md), which still says Cursor-Governance owns policy meaning and `.github` may own GitHub bindings. The authority section already says `.github` authors organization policy.
- Keep [CANONICAL_LAW.md](CANONICAL_LAW.md) as local operating law. `ORG_AUTHORITY_ABOVE_CG_LAW_V1` already places org semantics and org policy above it.

## Lane 4 — resume the November campaign record

Do not rewrite history to say the campaign ran.

- Append a status note to the November `CAMPAIGN.yaml` only after lane 0 evidence exists: A and B pull requests merged, admission still absent, release still unsigned, campaign not closed.
- Keep `status: execution_handoff_not_run` until a lane actually starts. Then record the live status from evidence.
- Carry D01 through D16 forward. Mark each `PASS`, `BLOCKED`, or `NOT_PROVEN` with the observation. Do not mark D05 `PASS` without a verified signature. Do not mark D10 or D11 `PASS` without a live required-check failure on a disposable pull request.
- Lane E (`l9-ci-core` required check), lane M (`L9-Ops-MCP`), and lane F (live ruleset denial) stay in the November contract. They activate only after a verified release. Until then they stay preparatory and `NOT_PROVEN`.

## Lane 5 — stop defining CI governance locally

[ops/config/vendor/l9-ci-core/org-runtime-contract.yaml](ops/config/vendor/l9-ci-core/org-runtime-contract.yaml) prohibits copied L9 governance packs in consumer repositories. Central defaults live in `l9-ci-core` at `.github/actions/resolve-governance/defaults/`: `execution-profiles.yaml`, `rule-modes.yaml`, `provider-requiredness.yaml`, `quality-thresholds.yaml`, `waivers.yaml`, and `promotion-policy.yaml`.

Local files differ from those defaults. Local `execution-profiles.yaml` sets `strict: true` and extra `allowed_events`. Core `main` defaults set `strict: false` and narrower events. Do not copy Core `main` over the local files blindly. Pin the Core revision that the organization required workflow actually runs, then compare.

For the six central filenames:

- If the central check no longer reads the consumer copy, replace the local file with a generated projection that records the Core revision, the source path, and the digest, and refuse local edits in a check.
- If this repository still needs a stricter local setting, keep only that delta in a local overlay that names the upstream default and cannot weaken it. `consumer weakening of centrally selected policy` stays prohibited.
- Update [ops/config/merge-authority.json](ops/config/merge-authority.json), which maps exemption policy to `.github/governance/waivers.yaml`, so the path remains valid after the projection.

`semgrep-finding-policy.yaml` and `semgrep-identity-map.yaml` are not in the Core defaults list. They are repository classification files that Core resolves under `.github/governance`. Keep them only as local classification, with a header that says they do not define organization policy. [ops/scripts/tests/test_l9_analysis_governance.py](ops/scripts/tests/test_l9_analysis_governance.py) currently requires `quality-thresholds.yaml` to name a policy file that exists under `.github/governance`. Update that test to the projection contract.

## Lane 6 — demote the surface profile claim

[ops/autonomy/surface_profile.yaml](ops/autonomy/surface_profile.yaml) opens with `Autonomy Surface Profile — SSOT for adapter A4 velocity + L4 local autonomy.` Hundreds of callers read this file, including L4, campaign execution, and the mode contracts. Do not delete it and do not move its operating rules into `.github`.

- Change the header so the file is the local operating binding for surface autonomy, subordinate to `.github` organization policy and to `CANONICAL_LAW.md`.
- Keep the existing keys and behavior. Add the upstream authority citation and the date of the demotion.
- Update comments that call this file the organization SSOT only where they make that claim. Leave citations that correctly name it as the local L4 and campaign contract.
- Add a check that fails if the header again claims organization SSOT status.

## Lane 7 — community files

`.github` [docs/BOUNDARIES.md](https://github.com/Quantum-L9/.github/blob/main/docs/BOUNDARIES.md) says `CONTRIBUTING.md` is inherited and must not be a local second owner. Labels are remote API state, not a seeded file.

- [CONTRIBUTING.md](CONTRIBUTING.md) still teaches cloning Cursor-Governance and creating `.cursor/rules`, `.cursor/skills`, and `.cursor/commands` symlinks. The `.github` `CONTRIBUTING.md` already forbids that ritual. Remove the local file so GitHub inheritance applies, after confirming this repository's class does not require a local copy. Update [ops/config/governance-runtime-contract.yaml](ops/config/governance-runtime-contract.yaml), which currently asserts a `CONTRIBUTING.md` pattern, so the check follows the inherited file or the projection receipt.
- [.github/labels.yml](.github/labels.yml) is a local taxonomy. The owner is `.github` `.github/labels.yml`. Replace the local file with a projection receipt that pins the upstream blob `4b4cf8021ba467e305c825bbfe05a5a6931f4036` only if a local reader still requires the path. Otherwise remove the local definition and record that label state is applied remotely. Do not invent labels.
- [.github/copilot-instructions.md](.github/copilot-instructions.md) calls `rules/*.mdc` the SSOT. The organization file is `.github` `.github/copilot-instructions.md` at blob `2749b2d4f4477df39d2000c2c019e54cf68449f9`. That organization file still says the policy source of truth is `CANONICAL_LAW.md`. Do not project that sentence into this repository. First correct the organization file on `.github` so it names organization policy and semantics as the authority, and names `rules/*.mdc` as local operating rules. Then replace the local Copilot file with a projection of the corrected blob, plus a short local section for Cursor-Governance review rules that cites those rules without calling them the organization SSOT.

## Lane 8 — enforcement proof

After a verified release and the consumer rebind:

- Positive case: the consumer binding accepts the verified release and shows source and digest.
- Negative cases: mutable `main` only, changed digest, unknown critical assertion, and a forbidden personal-account destination each fail closed at the owning action.
- Core: a failing policy makes `Analyze (central Core)` fail on a disposable pull request, and a valid case passes. If that cannot be shown safely, leave D10 `NOT_PROVEN`.
- Ruleset: a negative pull request is blocked by the live ruleset. If no safe negative pull request exists, leave D11 `NOT_PROVEN`.
- Ordinary authorized work still proceeds without a new approval step.

## Publication

Each repository change is a scoped commit, then `l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr`. Show the pull request URL. Do not merge. Admission, signing, and merge stay with the owner.

## Out of scope

Identity projection, which already derives from `.github`. Semantic Foundation edits. A new signer implementation. Credential creation. Mass edits of `rules/*.mdc`. Changes to unrelated dirty files on the current branch.

## Done when

- `verify_release.py` succeeds, or the remaining blocker names the missing owner key or signature.
- The local pin names the admitted source and does not claim admission before that verification.
- The November campaign record matches the evidence, and D01 through D16 are each dispositioned.
- The six central CI governance files are projections or bounded overlays of the pinned Core defaults.
- `surface_profile.yaml` no longer calls itself the organization SSOT.
- Local `CONTRIBUTING.md`, labels, and Copilot instructions no longer define organization governance.
- The plan pack exists under `docs/campaigns/12-13-26/org-authority-closure/`.
