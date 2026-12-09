# CTO-COMPILER handover (session_013kCcgNLTd6NHTiHvCT2To6)

On 2026-12-09 the operator moved the compiler lanes from DeepSeek PEC to Claude coding lanes, under CTO-COMPILER2. This folder keeps every spec and patch byte that existed only in the CTO-COMPILER container.

At handover:

- Compiler main was `9294e4ef50621e922fb3d68335c1f9d36a004a0a`.
- `.github` main was `067fb47b`.
- No PEC run was alive.

## Patches (`patches/`)

Each patch is `git format-patch --stdout <base>..campaign/<id>`. Apply it with `git am` and verify every blob against the lane report, because PATCH-ROUTE transport mangles bytes.

The prefixes below are sha256. The bases are as listed; every compiler lane is on `9294e4e`.

| File | sha256 | State |
|---|---|---|
| C-W1.patch | 586cbd2affa0… | r3 converged. On hold because `.github` v3.55.0 admits `calculus_ref` as required. |
| C-W3.patch | 5f4ed7ac5a0b… | Converged and queued at B-SCE. Re-verify against the admitted `repository_spec.schema` (#320). |
| REHEARSAL-GATE-PIN.patch | 5b0a1240577d… | Converged and sent to B-SCE. No PR is open. |
| REL20-NOTES.patch | 3e646c0bc810… | Published as compiler #150. |
| REL20-NOTES.recovered-164f091.patch | 14b6089ebaad… | Recovered draft that was the input to REL20-NOTES. |
| SCE-GOVCALLER.patch | 37a236d5773d… | r3 converged. Apply `aud-sce63.patch` first. Blocked on `docs/campaigns/sce-rel/cto-grants.json`. |
| aud-sce63.patch | cbb300d843a5… | The auditor's own commit (AUD-MASTER). Never revise it. |
| S-G10.patch / S-DRIFT.patch / S-RSET.patch | ebb53cf35e15… / f9d5634da251… / a35e08c3799c… | l9-state lanes, parked by the master. Never published. |

## Specs (`specs/`)

The `l9.program-execution.campaign-source.v2` source for every lane is stored as written. That includes the parked AUTH-RECON spec, whose conclusion is void, and DEPLOCK, which is parked on CG#1712. `compiler-queue.json` and `state-queue.json` are the PEC lane queues at handover.

## Briefs

`M2-S-RECOMPILE.md`, `M3-S-NODEBUILD.md` and `M5-S-STORAGE-EVIDENCE.md` are the State briefs that were sent to the master.
