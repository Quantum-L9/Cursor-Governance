---
name: Thin CLAUDE pointer
overview: Rewrite CLAUDE.md into a Claude Code load pointer for the refreshed AGENTS.md,
  INVARIANTS.md, and ARCHITECTURE.md. Keep the generated formatter block. Do not copy
  doctrine those files already own.
todos:
- id: rewrite-claude
  content: Replace CLAUDE.md with the three @ includes, one load sentence, and the
    unchanged formatter block
  status: completed
- id: check-claude
  content: Run tests/test_agent_rule_alignment.py and confirm the banned phrases and
    the three includes
  status: completed
isProject: false
built: true
status: built
---

# Thin CLAUDE.md pointer

Rewrite [CLAUDE.md](CLAUDE.md) in place. It is `managed` in [ops/config/root-file-protection.json](ops/config/root-file-protection.json), so the rewrite is allowed. Do not change that rule. Do not edit [AGENTS.md](AGENTS.md), [INVARIANTS.md](INVARIANTS.md), or [ARCHITECTURE.md](ARCHITECTURE.md). No commit unless you ask.

`l9-update-agent-docs` already defines this file as a load pointer: no doctrine, CI table, or registry dump. The current file is a second operating manual. Several lines now point at text that no longer exists, including the AGENTS.md CI checklist, the 2026-11-03 hook correction, and AGENTS.md as the module-count snapshot.

## What the file becomes

A short pointer. Claude Code includes are top-level `@` lines, not a fenced block.

- `@AGENTS.md` — operating brief
- `@INVARIANTS.md` — constitution (`POS-INV-01` through `POS-INV-21`, `BAN001`)
- `@ARCHITECTURE.md` — module roles and placement

One sentence: this file loads those three. Do not restate them here.

Copy the existing `<!-- BEGIN L9 FORMATTER OWNERSHIP -->` … `END` block through unchanged. Do not add the `l9-root-doc` marker. An unmarked file is preserved by [doc_root.py](.claude/skills/l9-update-agent-docs/scripts/doc_root.py); a marker would let a later compile replace this pointer.

## What comes out

Delete the design principles, the ERP import law, the code and XML samples, the Always / Ask / Never dump, the fake `@AI Agent Files/AGENT.md` import, and the references list. Those either repeat the three owners or contradict them:

- The XML sample treats a missing `noupdate` as the mistake. AGENTS.md says not to follow a universal `noupdate` rule.
- Intake-first is written as the commercial path. AGENTS.md says the commercial pursuit owner is the native `crm.lead` opportunity.
- The CI checklist and hook-count lines cite AGENTS.md sections the reconciliation removed.
- `.claude/rules/invariants.md` is not the constitution. `INVARIANTS.md` is.

Facts that are not in those three files, including the GMP report path and the `GPLedger.TradeDt` mapping, are not copied back into CLAUDE.md. Restoring one of them means appending it to AGENTS.md, which is out of scope.

## Check

[tests/test_agent_rule_alignment.py](tests/test_agent_rule_alignment.py) reads CLAUDE.md. On any line that is not itself a prohibition, do not write `5 layers`, `Layer Isolation`, `Integer not Many2one`, `18 invariants`, `architectural draft`, `wrap all reference data in noupdate`, `make update-all`, or `read` plus a BRS or `SUPERSESSION.md` path.

After the rewrite, run `python3 -m pytest tests/test_agent_rule_alignment.py -q`.

## Build evidence (auto)

- detected_at: `2026-11-25T17:30:56Z`
- conversation_id: `bfde0371-9f68-4fdd-8a3e-b878a79cf3a1`
- generation_id: `64551527-ae1a-4c00-a416-0568fd33ac5e`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/bfde0371-9f68-4fdd-8a3e-b878a79cf3a1/bfde0371-9f68-4fdd-8a3e-b878a79cf3a1.jsonl`
- todos at build time:
- `rewrite-claude`: completed
- `check-claude`: completed

