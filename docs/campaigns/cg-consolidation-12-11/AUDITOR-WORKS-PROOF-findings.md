# AUDITOR-WORKS-PROOF — findings

Lane spec: `docs/campaigns/cg-consolidation-12-11/lanes/AUDITOR-WORKS-PROOF.md`. No auditor was
launched.

## (a) Bundle currency — CURRENT

`ops/scripts/auditor_bundle_currency.py --json`, run against `/root/.l9/authority/.github`
(authority `origin/main` 31b8f3f2):

- admitted head resolved from the authority's own release records: release `v3.56.0`, commit
  `8dfbd788cd76d92ee2861ddd891815f8237baaea`. (`v3.56.0` is a release record, not a git tag.)
- `l9.projection/auditor-execution@1` (lock revision acbd296b): `ADMITTED_AND_CURRENT`,
  verified at the admitted head by `verify_profile_bundle(..., currency_revision=8dfbd788)`;
  components `authority_model`, `contracts`, `invariants`.
- `l9.projection/pr-audit@1` (lock revision f45e1d34): `ADMITTED_AND_CURRENT`,
  `BUNDLE_VERIFIED`, by the bundle's own admitted-mode verifier.

Not CURRENT is never reported as CURRENT: an unreadable authority checkout, an unresolvable
admitted head or a verifier that could not run is `UNKNOWN`, and the exit code is non-zero
unless every bundle is `CURRENT`. A STALE bundle is regenerated through the trusted-replay path
only, never by hand.

Why a new check: `auditor_mode.verify` judges currency at authority `main`'s tip; this check
judges at the latest admitted release head, which is what the operator ruling names.

## (b) Fresh auditor end to end — PROVEN

`tests/ops/autonomy/test_auditor_works_proof.py` registers a fresh auditor
(`register-auditor`), requests auditor mode, evaluates it, and asserts: ACTIVE, no blockers,
both bound projections loaded, every `load[].views` file readable and non-empty, and the
bundle digests equal the committed `bundle.lock.json` values. A session that never requested the
mode stays OFF. `audit_verdict.py check` accepts a valid `l9.audit-verdict/v1` PASS and refuses a
malformed one (`HEAD_SHA_NOT_FULL`).

The projection verifier is stubbed to ADMITTED in that test; currency against the live
authority is judged by (a), not by this test, so the test needs no authority checkout in CI.

## (c) Adopted-CTO commission — PROVEN

A CTO the master did not launch has a server parent other than the master, which failed the
hop check. The hop may now carry `adoption: {event_uuid}`: the operator-typed reparent event in
the CTO's own session. The auditor reads it with `get_event(session_id=<cto>, event_uuid=...)`
and accepts the hop only if it is operator-typed (no machine origin, operator client evidence, no
tool-result shape) and its text, under the same grammar `register-cto --instruction-id` is
bound to, instructs the session to report to exactly the hop's issuer. The chain still roots at
the master's operator-typed `/lcto`. Tests: `test_auditor_adopted_cto_commission.py` (accepted;
refused with no event in the transcript; tool-made, no-client-evidence, other-master,
non-reparent, wrong-uuid and wrong-session events; malformed adoption; root still required;
sender-side `launch_delegation(..., adoption_event=)` requires a reparented role record). The
239 existing commission, launch-record, attestation, reparent, reports-to and role tests stay
green.

Lane-local design decision: the auditor cannot read the CTO's role record (another container)
and the omi receipt id is a hash of the typed prompt, not derivable from an event, so the
verifiable binding is the typed event itself. Open to the master: if a different binding is
wanted, only `_adoption_reason` changes.

## (d) Classifier denial of a `role:auditor` seed — FINDING (hypotheses)

The classifier's decision text was not observed. Everything below is read from the repo and is a
hypothesis; which one fired is UNKNOWN.

What the seed is: `create_session` args from `projection_mode._create_session_args`: `source_url`,
`model`, `effort: medium`, `permission_mode: auto`, tags `cto:<id>` and `role:auditor`, a title,
an ~11 KB `append_system_prompt` (`render_auditor_prompt`, from `governance/cto-mode/MODE.yaml`
`operating_protocol.auditor_system_prompt`) and the brief as `prompt`. No `extra_allowed_tools`.

The builder seed has the same `permission_mode`, `effort`, `source_url`, and shares the
boilerplate ("overrides any other reporting instruction", pre-authorized read access, "never
bypass hooks"), yet is not denied. So the shared fields cannot by themselves explain the denial.
What only the auditor seed adds:

1. the `role:auditor` tag with a `register-auditor` first action;
2. instructions to read another session's events (`get_event` / `get_session`) and the
   `L9-Launch-Record` line asserting a chain of operator-typed commands in another session;
3. an independent-reviewer framing with "never call a cross-session messaging tool";
4. operator-consent assertions made on the operator's behalf ("operator decision ... verbatim").

Proposed route needing no prompt (no classifier bypass): keep `permission_mode` at the plain
default, add no `extra_allowed_tools`, and make the seed a short pointer: the session id, the
lane id and "read `governance/cto-mode/MODE.yaml` `operating_protocol.auditor_system_prompt` and
the brief in your checkout, then follow them". The long rules then arrive as repository content
the auditor reads itself, not as launch-time instructions asserting authority. If a prompt is
still shown, the fix is for the operator to allow `create_session` in settings, never a reword
that hides the content. Validate by launching one auditor only after the operator lifts the
no-auditor ruling.
