# MEM-HOOK-CANARY — evidence (S5, S7, P5, P6)

Lane spec: [`../lanes/MEM-HOOK-CANARY.md`](../lanes/MEM-HOOK-CANARY.md).
Authority: [`memory-hook-write-qualification-plan.md`](../../memory-12-07-26/memory-hook-write-qualification-plan.md)
rows S5, S7, P5, P6; [`MEM-HOOK-QUAL.md`](../../MEMORY-OPERATIONAL-ACTIVATION/lanes/MEM-HOOK-QUAL.md) gap G1.

Status: **NOT RUN — waiting for the CTO's `GATE` (MEM-REBIND-347, CG pin 3.4.7, not merged yet).**

## Pre-gate observations (2026-12-10T19:24Z)

| Coordinate | Observed |
|---|---|
| Cursor-Governance `origin/main` | `96c2dc4a77cff7c147f9d56d1723c67b25658c65`; `ops/config/memory-binding.json` `expected_package_version` = `3.4.5` (MEM-REBIND-347 not merged) |
| Hosted Memory (`https://memory.quantumaipartners.com/readyz`) | `package_version` `3.4.7`, `contract_version` `memory-control-plane/v1`, `status` `complete`, `degraded_reasons` `[]` |
| SessionStart carrier | `hook_carrier=hosted`, `health=OK`, `namespace=cursor-governance` |

## Method

- **Entry points (CTO ANSWER MCV-D3).** After `GATE`, `origin/main` at the
  MEM-REBIND-347 merge is merged into the lane branch. S7/S5: the registered Claude
  `SessionEnd` command form (`l9_hook_exec.sh --class observer session_end_close.py`),
  run from the lane worktree `/root/.l9/gov-worktrees/claude-code__mem-hook-canary`
  at that bound revision, fed this session's SessionEnd payload on stdin. P6/P5:
  this lane PR's first `make pr`, from the same worktree. The shared governance
  clone `$HOME/.cursor-governance` is not fast-forwarded. Each run records its path
  and `git rev-parse HEAD`.
- **Switch hygiene.** Each canary command sets its switch inline for that one
  process only. Every other command is shown with the switch unset (`env | grep`).
- **Token count (§8.15).** The hook transport issues no log line per token, and
  this lane adds no code. Token requests are counted from outside the process:
  `strace -f -e trace=write,sendto,sendmsg` records every TLS ClientHello, and the
  ClientHellos whose SNI is the issuer host `quantum-ai-partners.us.auth0.com`
  (`ops/config/memory-auth0-onboarding.yaml:8`) are counted. `ops/lib/safe_https.py`
  `exchange` opens one connection per request, so each such handshake is one issuer
  request: the OIDC discovery GET (at most once per process,
  `ops/memory/hosted_hook_transport.py` `_token_endpoint`) plus token POSTs.
  Method validated against `curl https://memory.quantumaipartners.com/readyz`
  (one SNI ClientHello observed). Accepted by the CTO (MCV-D3) with these limits:
  it counts issuer **connections**, not tokens; each process that requests a token
  also makes one discovery request, so tokens = issuer connections minus one
  discovery per token-requesting process; it cannot see whether the issuer granted
  or refused a request.
- **Read-back.** By receipt id through a sanctioned read route only; never the
  operator CLI `write`/`ingest`, never the provider.

## Rows

| Row | Command | Exit | Receipt | Tokens observed | Read-back | Verdict |
|---|---|---|---|---|---|---|
| S7 | — | — | — | — | — | NOT RUN (gate) |
| S5 | — | — | — | — | — | NOT RUN (gate) |
| P6 | — | — | — | — | — | NOT RUN (gate) |
| P5 | — | — | — | — | — | NOT RUN (gate) |
| Cursor SessionEnd | — | — | — | — | — | GAP: no Cursor surface in this campaign (master ruling) |
