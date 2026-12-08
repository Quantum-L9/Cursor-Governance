# A1 — Canonical auditor launch role

Campaign `conformance-auditor-2026-12-08`, lane A1 (builder). Repository: Quantum-L9/Cursor-Governance.
Advisory source: PR #1608 head `3ac557e`, "PR Audit skill -> auditor 1.md" §5 Conflict D and §9. It was
re-verified against `origin/main` `ef1eff3`. It is not law.

## Problem (verified at `ef1eff3`)

- `ops/autonomy/projection_mode.py:370` declares `LAUNCH_ROLES = (ROLE_CODING_AGENT, ROLE_CTO)`.
  `cto_mode.py launch-spec --role` offers only those two roles.
- An auditor is launched as a coding agent with `Brief-Kind: auditor`. That launch has three gaps:
  - Its system prompt is the coding-agent prompt plus `AUDIT_VERDICT_INSTRUCTION` (`ops/autonomy/cto_mode.py`).
    It tells the session to register with `register-child` and to bind `/coding-agent` mode.
  - Nothing makes `/auditor` mode (`governance/auditor-mode/MODE.yaml`, `ops/autonomy/auditor_mode.py`)
    mandatory before an audit.
  - Nothing registers the session with `session_role.py register-auditor`. That registration is the role
    record that `swarm_role_gate.py` and `swarm_pool_posttool.py` already recognise by the
    `register-auditor` marker in `append_system_prompt`.

## Change

1. `governance/cto-mode/MODE.yaml` `operating_protocol.auditor_system_prompt` holds the canonical auditor
   launch prompt. It is the only place the prompt is written, and `{cto_session}` is its only placeholder.
   It carries six things:
   - the REPORTING rule, the same sentence as the child prompt;
   - the one bootstrap path, which is the child's;
   - `session_role.py register-auditor --cto-session {cto_session}` as the FIRST ACTION. This registration
     only narrows the session;
   - THEN `/auditor` mode (`auditor_mode.py on`). No audit judgement and no test commit happen until it
     reports `ACTIVE`;
   - the one-PR-per-lane audit duties: failing tests go on the lane PR, together with the byte-identity
     check;
   - audit it yourself, with no merge and no publication.
2. `ops/autonomy/projection_mode.py` changes in three ways:
   - `ROLE_AUDITOR = "auditor"` joins `LAUNCH_ROLES`, and the `--role` choices list it.
   - `render_auditor_prompt` renders the prompt from the contract.
   - `check_auditor_system_prompt` fails closed when the template is malformed, or when it lacks a required
     token, names a send tool, carries a second bootstrap, or carries `register-cto` / `register-child`.

   `build_launch_spec(role="auditor")` renders that prompt and prepends the tag `role:auditor`. The
   coding-agent and cto branches are untouched.
3. `ops/autonomy/cto_mode.py` `launch-spec --role auditor` requires a brief. It judges that brief exactly as
   today, and it refuses any kind other than `auditor` with `AUDITOR_ROLE_BRIEF_KIND_MISMATCH` (exit 4,
   decided before the stub preflight). It then appends the existing `AUDIT_VERDICT_INSTRUCTION`, the
   `audit_verdict.py` grammar, and `audit_verdict_template`, exactly as for a `Brief-Kind: auditor` launch.
4. `commands/lcto.md` gets one launch-role line.

No new registry, mode file, publisher or role record. `session_role.py`, `auditor_mode.py`,
`governance/auditor-mode/MODE.yaml`, `swarm_role_gate.py` and `audit_verdict.py` are unchanged. The role
grants no write effect (lane A3).

## Acceptance

- `cto_mode.py launch-spec --role auditor --brief <Brief-Kind: auditor brief>` prints a create_session spec
  in which:
  - `role` is `auditor`;
  - `append_system_prompt` is `render_auditor_prompt(contract, cto)` followed by `AUDIT_VERDICT_INSTRUCTION`;
  - the first action is `session_role.py register-auditor`, then `auditor_mode.py on`, and every audit is held
    until the mode reports ACTIVE;
  - `swarm_role_gate` classifies it as an auditor launch, and `swarm_pool_posttool` records it as role
    `auditor`.
- `swarm_role_gate.py` admits that launch-spec auditor output for a `create_session` by a root CTO and by a
  reporting CTO. A coding-agent prompt carrying the verdict block is still denied to a reporting CTO
  (`CTO_TIER_REASON`). Master ruling M-A1-2: today's witness was the child prompt plus the verdict block,
  which was denied as non-canonical. The fix is on the prompt side only; `swarm_role_gate.py` is unchanged.
- `--role auditor` with a builder or docs brief, or with a brief that has no kind line (which means builder), is
  refused `AUDITOR_ROLE_BRIEF_KIND_MISMATCH`. Without a brief
  it is refused `BRIEF_REQUIRED`.
- `--role coding-agent` with `Brief-Kind: auditor` keeps today's behaviour (tested): it uses the coding-agent
  prompt plus the verdict instruction. Running campaigns do not break.
- The auditor spec carries the tags `role:auditor` and `cto:<cto session>`, the model from `--model`, the
  audit-verdict grammar block, and `audit_verdict_template`.
- Coding-agent and cto specs are byte-identical to `origin/main` for the same inputs. A golden test runs
  `origin/main`'s `projection_mode.build_launch_spec` / renderers against the same contract.
- The `projection_mode.py` role selector and the `--role` choices list auditor.
- A targeted pytest of the touched modules passes locally. The full suite is reported NOT RUN (gate).

## Decisions

- **The prompt is a MODE.yaml block, not code.** The brief forbids writing it by hand in code. Like the child
  and reporting-CTO prompts, its required tokens are checked when the contract loads.
- **`register-auditor`, not `register-child`.** This is the existing auditor role record (G13). The launch
  gate and the pool observer already key on its marker. It narrows the session like a child's record and
  confines its writes to test paths.
- **The verdict grammar is reused, not restated.** `AUDIT_VERDICT_INSTRUCTION` stays the single source in
  `cto_mode.py`. The auditor role appends it exactly as a `Brief-Kind: auditor` launch does.
- **B9 ruling (pending the CTO).** `test_projection_mode_reuse.py::test_5_projection_mode_itself_is_unchanged`
  forbids the `projection_mode.py` edit that this lane requires. It is replaced by a behavioural golden that
  checks coding-agent / cto output is byte-identical to `origin/main`, under `invariants.spec_self_check`.
