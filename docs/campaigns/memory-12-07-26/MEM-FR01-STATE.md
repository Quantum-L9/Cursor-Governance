# MEM-FR01 observed final state (wind-down, master M-MEM-012, 2026-12-09)
Memory CTO session_0144YsS1PeqpLHhHQpgMJLRH; master session_0144YsS2S1kQ668c57hE8RJQ.
## Merged
- l9-graphiti-memory#309 MEM-I9b (supersedes #305): merged e86307a1. #305 closed as superseded.
- Cursor-Governance#1773 MEM-G6-SEED (grants: Memory auditor session_0144YsS3gHmnZQ2j8WiV3svX + MEM-G6 path grant; lanes/MEM-G6-SEED.md; lanes/AUDITOR.brief.md sha256 bac203b1…): merged 8b37b511. #1745 and #1765 closed as superseded (the ADR-0052 footprint gate refused adding files to an open PR).
- Cursor-Governance#1791 MEM-G6 (RECONSTRUCTED spec; auditor locked tests applied via git am, commits 2b8da1f203db200b704ade0e4a6a6482f57b9a78 + f094ccd10a3e4c9d9cad358d0f457526fbed7fae, test file blob 4e0bb511): MERGED 2026-12-09T17:56:19Z as 9edf76cf. 351695c7 / 7d237c38 were the auditor's local ids before git am re-created them; GitHub REST returns 422 for them.
## Open
- l9-graphiti-memory#306 release 3.4.7 cut, head 9704edf4: HELD. Protected carriers P1 Dockerfile:9, P2 Dockerfile:62, P3 .l9/deployment.yaml:8, P4 .l9/deployment.yaml:258 are unapplied. The operator's line "APPROVED: P1-P4 version carriers 3.4.6->3.4.7 on memory#306" was typed in the master session, and the builder session_0144YsS2BgYZvy7HT94ujoLy refused it as relayed. It needs that line typed in that session. Only the P4 deployment-profile test is red.
- l9-graphiti-memory#308 and #295 (corpus projection): foreign, not assigned to this campaign.
## Unfinished
- MEM-G6 audit of #1791; MEM23 (doctrine amendment, CG CTO) follows MEM-G6.
- Finding MEM-FR01-G13-COMMENT (routed to the CG CTO): the G13 gate refuses an auditor comment whose text names a cto-grants.json path.
- The original MEM-G6 artefacts (0f3cfd75 / c96f4156 / agent/p3-mem-cg-a/MEM-G6) were lost with their container; this campaign's spec and tests are reconstructions.
