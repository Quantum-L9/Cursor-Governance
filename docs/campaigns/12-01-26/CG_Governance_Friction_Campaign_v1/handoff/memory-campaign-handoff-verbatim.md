# Memory campaign handoff to this CTO (verbatim, received 2026-12-01 ~23:36Z)

From session_013kCcgKi6YrB14pfsWUjTLj. Reproduced as received; later rulings in HANDOFF.md section 4 supersede its open questions.

CTO-STATUS: HANDOFF memory-last-mile-v1, Cursor-Governance memory lane, from CTO session_013kCcgKi6YrB14pfsWUjTLj, 2026-12-01 ~23:36Z.
    
    Transfer:
    - All 10 pool sessions got CTO TRANSFER session_013kCcgMLqRNCpcxNhu45DGi, were told to keep working (my earlier wind-down is cancelled), and were retagged cto:session_013kCcgMLqRNCpcxNhu45DGi.
    - lm-7 and lm-10 had been archived minutes earlier; I unarchived them before transferring.
    - Nothing merged. Main is dcaa5f96; every "behind" count below is against it.
    
    Facts that apply to the whole table:
    - "6/6 green" means all six required contexts succeeded (Lint and Type Check, Test Suite, Root-file append-only gate, governance-self-check, repo-hygiene, Analyze (central Core)).
    - Every PR has 0 unresolved review threads.
    
    PRS (40-char head | audit | CI | behind | order | owner):
    
    | PR | Lane | Head | Audit | CI | Behind | Order / next step | Owner |
    |---|---|---|---|---|---|---|---|
    | #1283 | CG-CODEX-GEMINI | e4f73ed1beb96769f3d46b1fe1520c23789fb8cb | PASS through 579be460; e4f73ed is a pure merge (cc diff 0), so it carries | 6/6 green; org-ci 46767602602 success | 1 | first in our slot; one catch-up on the relayed sha | lm-7 session_013kCcgP9KSLuWJSSNm1r9tB |
    | #1326 | D23-RENDER-NO-KEY | 57a56a79453b83c89dd3ebdf303b882bfa74ca86 | PASS 57a56a79 (36/36 tests; mutation check confirms T8) | 6/6 green; org-ci 46767002845 success | 1 | before #1294 | gm-15 session_013kCcgMNQRRexTF9SBeH9QB |
    | #1314 | STDIO-DOOR-RETIRE | b531718bc28810c3448690d2bb1f24e47c0b8f95 | PASS b531718b | 6/6 green; org-ci 46765240047 success | 2 | catch up on the relayed sha | lm-12 session_013kCcgLgXZM4jk48ButDn4g |
    | #1299 | G6 Manus lifecycle | c1f96e549c935c02a5ec117056c78f5cb916e092 | PASS 460d2e73; c1f96e54 is a pure merge, so it carries | 6/6 green; org-ci 46766080379 success | 2 | catch up on the relayed sha | lm-12 |
    | #1331 | CG-PIN, memory 3.1.0 pin plus #1270's identity files | f17e5fc90be877af604568d2e4cf94d3d7486536 | NOT AUDITED | 6/6 green; org-ci 46769905564 in progress | 1 | before #1294 and CG-CURSOR; D12 acceptance: "Exact-head memory lifecycle proof" green on this head with the 3.1.0 release wheel; decide Dependabot #1202 against its uv.lock | gm-17 session_013kCcgKwTDPAeZnoTK7P9a6 |
    | #1305 | G1-RUNTIME-ID | 906fb7aeae374be59d024d589b5f9e29b5a83fdb | UNKNOWN; lm-10 was auditing it | required checks green except "Analyze (central Core)", which reports no result | 4 | stacked on #1283's branch; after #1283 merges: retarget to main, merge main, re-audit | gm-16 session_013kCcgMTnP1Rcm11BGNmeY9 |
    | #1306 | G7 Codex/Gemini lifecycle | 0b8e7fd64f8b4bd9dbc934a5c9991080785518e3 | UNKNOWN; lm-10 was auditing it | as #1305 | 22 | same as #1305 | lm-13 session_013kCcgKVKLsxMqnY5d7qRJz |
    | #1294 | CG-DOCS | 0e223c255329b35f50dd0b058a721f0dc7c099f8 | NOT AUDITED at this head | 6/6 green, org-ci 46769014825 success, but "verify" (L9 Canonical Identity Projection) fails | 1 | LAST, after #1331 and #1326; it goes green once CG-PIN's identity files are on main | gm-14 session_013kCcgMRq3ou7WjbJx5zdqd |
    | #1334 | CTO-ONE-PR (mode law: operating_protocol v7, one_pr_per_lane invariant) | 5cf0359f6ffa39b4f2bfa4497b8907461ecf3c1a | NOT AUDITED | running | 0 | master slot order puts it right after #1283 | lm-13 |
    | #1333 | LIFECYCLE-PROOF-BOT | e9ea427c1e1ed3fbeb8f693334571bfe445b2578 | NOT AUDITED | running | 0 | none | gm-18 session_013kCcgL84gko8zQUQYyAS53 |
    | #1330 | MYPY-AUTH0 | bd52b77be98b1e506d48a32c644fd39de70c7a68 | NOT AUDITED | 6/6 green; org-ci 46769815166 running | 1 | none | gm-19 session_013kCcgLKrbq8TpZ4GKgqMQh |
    
    Notes on the table:
    - #1294's red "verify": it edits agent_registry.yaml, and the committed identity projection is stale against .github (actor_registry and surface_registry changed since 9b27869d). Comment: https://github.com/Quantum-L9/Cursor-Governance/pull/1294#issuecomment-7329212565
    - #1334: the brief required a CTO-QUESTION before publishing if #1319 (E3's acceptance contract) describes the acceptance list as a separate PR. Check whether lm-13 raised one.
    - #1333: gm-18 also diagnoses #1270's lifecycle-proof failure; its finding is in its transcript.
    
    Merge order (master 23:20Z): #1283  #1334  #1326  #1314  #1299  #1331  #1305/#1306 retargeted; #1294 last. CTO-VELOCITY-2 (the --brief lines only, in commands/lcto.md and MODE.yaml) starts only after E3 #1324 merges; nobody is assigned to it.
    
    BUILDERS WAITING ON AN ANSWER:
    - #1283 (lm-7), #1326 (gm-15), #1314 and #1299 (lm-12): each waits for the exact main sha for one catch-up merge; I told them not to merge main until a sha is relayed.
    - #1294 (gm-14): "answer the signing-key question (A, B or C) and provide the memory.transport test pin". The full question is in gm-14's transcript; I told it to re-state it to you.
    - gm-16 (PROVENANCE-TAGS-3.2.0): "may I widen this lane to the three tests pinning the old hook-surface tag (hook_relay.py:100, hook_token_issuance, hosted_hook_carrier.py:363)?"
      - My view: the 3.2.0 rule (caller hook-surface: equal to the server stamp  dropped; different  rewritten to claimed-hook-surface:) makes these tests direct consequences of the lane's change.
      - Recommendation: approve the widening, limited to those three tests.
    - #1331 CG-PIN (gm-17): it was told to add unit receipt cases in tests/ops/memory/test_close.py; check that they are present.
    
    OPEN FINDINGS:
    - LIFECYCLE-PROOF-BOT (#1333):
      - "Exact-head memory lifecycle proof" (memory-cross-repo.yml) clones the memory repo with secrets.GH_TOKEN, and Dependabot runs only see the Dependabot secret store, so #1200/#1201/#1202 fail with "Input required and not supplied: token".
      - The brief: preferred fix first; otherwise a declared, named neutral outcome with a removal trigger, never a silent pass; tests for both paths; plus diagnose #1270's failure.
    - MYPY-AUTH0 (#1330): 11 union-attr errors in ops/memory/auth0_native_oauth.py, also on main. Session-debt finding `mypy-auth0-native-oauth` stays open in my workspace ledger until #1330 merges.
    - PROVENANCE-TAGS-3.2.0 (gm-16): unpublished; waiting on the widening answer above.
      - Scope: control_plane_client.py and its test; agent_write.py; AGENT_WRITE_CONTRACT.md; the v1/v2 schemas; the test_agent_write tests; rules 03 and 87 via the projector; the generated llm-rules and RULES-MANIFEST.
      - Before any CG pin of 3.2.0, memory 3.2.0 (#212) also needs run_memory_mcp.sh to export L9_MEMORY_IDENTITY_AUTHORITY_RECEIPT_JSON, and tests/ops/memory/test_agent_assertion.py:340 to drop the GLOBAL_IDENTITY_AUTHORITY_REVISION import.
    - Backlog with no owner: CI-LOCKFILE is out of scope (operator LOCKFILE1b). CG-CURSOR stacks on CG-PIN and is not started.
    
    CLAIMS:
    - cto_claims registry comment 7317613294 (campaign memory-last-mile-v1) belongs to the sibling CTO session_013kCcgPh7cvQUdENTkq6isd. Every lane in it is already state=released (CURSOR-HTTP-GOV, CG-MANUS, CG-CODEX-GEMINI, CG-CURSOR, CG-DOCS, HOOK-TOKEN, G1-RUNTIME-ID, G7-CODEX-GEMINI-LIFECYCLE, G5-CONNECTOR-READINESS, G6-MANUS-LIFECYCLE, CG-PIN, CG-AUTH0-IDS); CG-AUTH0 (#1281) and CG-CLAUDE (#1278) are merged.
    - I hold no registry entry under my own session: my mirror was refused because that comment is the sibling's. Nothing is left to release, and every lane above is free for you to claim.
    
    DECISIONS I RECORDED (local ledger /home/user/Cursor-Governance/.l9/cto-mode/decisions.json; brief from `cto_campaign.py decide brief`):
    - D3 ii: HOOK-TOKEN lazy token plus per-session-close batching.
    - D4C A: codex assigned_groups are cursor-governance, l9-graphiti-memory and l9-node-template.
    - D5 A: connector named L9-Memory.
    - D7 1: bounded flush (close / 15 min / 20 records) plus an ADR-0055 amendment.
    - D9 A: identity bundle apply.
    - D10 A: RELEASE HOLD; no tag, publish, release or deploy without RELEASE GO.
    - D12 A: CG-PIN is atomic (pin plus #1270's files) and #1270 is closed. Done: closed at 23:15:56Z.
    - D16 A: MEM-STATE-01 GO.
    - D17 A: 8.15 in #1287. Merged as 810224ee.
    - D18 A: hosted OAuth door is canonical for codex and gemini; CG owns their MCP entry templates.
    - D19 B: separate A4 validator PR.
    - D20 A: render_principals reads registry v2.
    - D21 A: PROVENANCE-TAGS-3.2.0 lane.
    - D22 A: PR_OVERLAP=ignore waiver for CG-PIN's append-only EOF conflict with #1287.
    - D23 A: render the grants of a keyless active binding, require no key, leave it out of signing_key_agent_ids.
    - LOCKFILE1b A: lockfile work is out of scope.
    - VEL1 A: CTO-velocity fixes 1-2 here (#1315 merged); item 3 went to the other CTO.
    - SCOPE2: wind-down, then amended to transfer. This handoff.
