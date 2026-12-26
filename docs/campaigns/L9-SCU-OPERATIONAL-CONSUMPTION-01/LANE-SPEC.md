# L9-SCU-OPERATIONAL-CONSUMPTION-01: lane spec

Strategic Capability Utilization, operational consumption. One builder lane in
`Quantum-L9/Cursor-Governance`; every other repository is read-only. This is not the
December Semantic Capital Utilization campaign (`docs/campaigns/scu-2026-12/`), and
it builds none of the SCU Node in `docs/roadmap/Strategic-Capability-Utilization/`.

## The gap

The capabilities existed and nothing connected them to behaviour at the moment they
mattered (reconnaissance at `205a232`):

- No hook read `AskUserQuestion` or the agent's closing text. Vault-first was wording
  in a skill and a rule.
- `~/.claude/l9/skill-usage.jsonl` recorded a Skill or Context7 call when it was
  attempted, with no time and no outcome. A `capability_bind.py` or
  `topology_query.py` run left no record. Recommended and invoked were never joined.
- `bootstrap_capability_preflight.sh` printed fixed doctrine and named no route.
- The secrets route matched only the vault's own vocabulary: "I need an API key for
  Sonar" reached no skill.

## What this lane adds

| Piece | File |
|---|---|
| Evidence and obligations (one module) | `ops/autonomy/capability_evidence.py` |
| Check at `AskUserQuestion` and first new source file | `environment/agents/adapters/claude-code/hooks/capability_utilization_pretool.py` |
| Recording and plain-text check at Stop | `environment/agents/adapters/claude-code/hooks/capability_utilization_stop.py` |
| Routes at SessionStart | `bootstrap_capability_preflight.sh` (four lines) |
| Credential need reaches `l9-secrets`; no repeat of an invoked skill | `skills/AUTONOMY_MANIFEST.yaml`, `user_prompt_skill_router.py` |
| Report | `ops/scripts/capability_utilization_report.py` |

Reused, not rebuilt: the hook launcher and its timing ledger, the settings template
and its reconciler, the skill router and registry, `capability_bind.py`,
`vault_http.py`, `topology_query.py`, the transcript readers in
`ops/autonomy/operator_merge_instruction.py`, and the existing usage log.

## Decisions

1. **Evidence comes from the transcript, not a PostToolUse recorder.** The host fires
   no PostToolUse hook for a command that exits non-zero, and an unbound `--check`
   exits 1. A recorder there would miss the "unavailable" answers. The transcript is
   read only at a decision boundary and once per Stop, so it adds nothing per command.
2. **Observers, not gates.** Both hooks deny when they run. When one cannot run, the
   call proceeds: a utilization check must not become a new way for a session to be
   unable to ask a question or write a file. The launcher's gate table is unchanged.
3. **Bounded.** Two denials a credential name, one for the reuse check, two Stop
   blocks a session, each obligation raised once. After that the action is released
   and the release is recorded.
4. **No status at SessionStart.** The secrets receipt of an earlier bootstrap in this
   container still said `IDENTITY_ABSENT` while the live check bound from Infisical.
   The preflight names the command and says its output is the status.
5. **Not enforced: "the router recommended a skill and it was not invoked".** Blocking
   on it would force discretionary work. The report counts it.

## Seams outside this lane's write paths

| Seam | Owner | What is missing |
|---|---|---|
| S1 | #2376 (`ops/secrets/session_start_secrets.py`, SessionStart bootstrap) | A workspace's `.l9/session/secrets-plane.json` can hold a failed bind from an earlier bootstrap while the identity is present. Evidence in EVIDENCE.md. |
| S2 | Topology lane (`ops/scripts/topology_query.py`) | `find` always calls GitHub before searching and leaves no record of a query. An offline `find` over the cache would let the reuse check run with no network. |
| S3 | `ops/autonomy/local_execution_gate.py` | A command whose first word is a quoted variable (`"$PY" script.py`) is refused as `GATE_WRAPPER_UNPARSEABLE`. A fresh agent and this lane both hit it running the vault check. |
| S4 | `Quantum-L9/.github` | L9-SCU-001 is approved for admission and not admitted. Nothing here cites it. |
| S5 | Claude Code host | No `agent_id`-scoped transcript is given to a hook, so a native subagent's own vault or Topology call is not visible to the parent session's evidence. Cost: one bounded denial. |
