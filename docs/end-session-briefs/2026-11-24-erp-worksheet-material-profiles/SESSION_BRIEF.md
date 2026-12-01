# Session brief and campaign close-out: ERP worksheet material profiles

| Field                 | Value                                                                                      |
| --------------------- | ------------------------------------------------------------------------------------------ |
| Campaign id           | `erp-worksheet-material-profiles-2026-11-24`                                               |
| Repository            | `cryptoxdog/IB-Odoo_19` (branch `Staging`)                                                 |
| CTO session           | `session_013kCcgPVoynUdypfejyca52` (Claude Code cloud, `/lcto` CTO mode)                   |
| Period                | 2026-11-24 (one working day); closed by the operator on 2026-11-30                         |
| Swarm                 | 3 pool agents, launched once and reused for every lane; all archived at close              |
| Base at start         | `Staging` `af2e572cf4cc4202a3b75814f5ad755a839350f5`                                       |
| Staging after the CTO | `e6df8cf3ccc22ce34c24e9fe2452c6fbd8aa3842` (#653), 2026-11-24                              |
| Staging at close      | `9d8aa30cb528dd6acef41ba85ab6588d6da7ad7f` (2026-11-30; later work is not this campaign's) |
| State                 | Converged. No open pull request, no unpushed work (`session_debt.py status`: PASS)         |

The machine-generated close-out receipt is [CLOSE_OUT_RECEIPT.md](CLOSE_OUT_RECEIPT.md)
(`session_debt.py handoff`). The two briefs beside this file are
[GOVERNANCE_FRICTION_BRIEF.md](GOVERNANCE_FRICTION_BRIEF.md) and
[CTO_SWARM_OPERATIONS_BRIEF.md](CTO_SWARM_OPERATIONS_BRIEF.md).

## 1. Outcome

Twelve pull requests reached `Staging`. Eleven were merged by the CTO on the
operator's instruction ("merge", 2026-11-24) through
`ops/autonomy/stack_safe_merge.py`, each on a green `CI Gate Result`. The twelfth,
#647, was revised by the swarm, proven on the Enterprise fixture, and merged by the
operator on 2026-11-25.

The campaign started as an audit of PR #649. The operator kept that PR only as a
statement of intent; it was closed and none of its code was used.

| Area                        | Delivered                                                                                                                                                                                                                       | PRs              |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------- |
| ERP material-profile loader | `make import-erp-material-profiles` rebuilt in place: it reads worksheets over SQL (`BuySell`, `WKSDetail`, `Address`) and writes profiles on the ERP site or company. The CSV input is retired. Third production permit phase. | #652, #654, #655 |
| Campaign pack and law       | Campaign pack with operator decisions D1 to D16; `AGENTS.md` correction, ADR-132 amendment, mapping document                                                                                                                    | #651, #653       |
| Command centers             | Admin, Sales, Logistics and Operations command centers open from the Dashboards tile; Admin dashboard, Operations dashboard and Export are `auto_install`                                                                       | #656, #658, #660 |
| Attachments and web leads   | One attachment viewer on seven screens (open on click, previous and next, separate download); formatted payload and broker reasoning on the web lead form                                                                       | #657             |
| Home screen                 | A Pipeline tile (Opportunities, Intakes, Matching, Offers) and a Web Leads tile. Pipeline Opportunities derives CRM's own action at click time, so Enterprise views follow it.                                                  | #659             |
| Map write guard             | Pre-existing operator PR, included in the integration run                                                                                                                                                                       | #648             |
| ERP imports on production   | Operator PR of 2026-11-23, revised onto the stack: one production gate, the retired CSV driver dropped, the red test job diagnosed as a test-selection defect and fixed                                                         | #647             |

## 2. Evidence at merge

Enterprise integration, run by the CTO in a disposable worktree with the
`plasticos-pr-integration` skill, Odoo 19 Enterprise from
`Quantum-L9/odoo-enterprise` at `3225e0e80692b77e49e0bfe021aab0ee6f757b96`, pinned
fixture `odoo_test_tpl_ee_c9e8a81f52f23680`.

| Gate                                                      | Result                                                      |
| --------------------------------------------------------- | ----------------------------------------------------------- |
| Fixture built from empty on the combined tree, 75 modules | Passed                                                      |
| Full install-smoke                                        | Passed                                                      |
| Odoo tests, 15 changed modules                            | 1,771 run, 1 failed, 0 errors (first run)                   |
| The one failure                                           | #659: Pipeline Opportunities lacked the Enterprise map view |
| Re-run of `plasticos_crm_bridge` on the fixed head        | 159 run, 0 failed                                           |
| Changed pure-Python tests                                 | 410 passed                                                  |
| #647 on Staging: smoke, migration `19.0.1.6.4`, 2 modules | Passed; 27 Odoo tests run, 0 failed; 482 pure tests passed  |

`Staging` at `a6fe19f` was byte-identical to the tested combined tree
(`git diff` empty against `4461181`). #653 then added documentation only.

GitHub CI could not have found the #659 defect: it runs no Odoo.

## 3. Not proven

- No run against the restored ERP database. The loader is tested on fixtures. The
  classification rate on real worksheets is UNKNOWN.
- No browser check of the tiles, command centers, attachment viewer or reasoning
  panel.
- The production SSH path of #647 has run only against a stand-in `ssh`. How
  Odoo.sh reaches the restored ERP SQL Server is UNKNOWN.
- `plasticos_semantic_kernel` is outside the fixture roster; the view #659 edits in
  it was not loaded.
- `plasticos_accounting` showed no runtime tests in the per-module statistics; the
  payment-terms change is proven to load and migrate only.

## 4. Operator actions owed

1. On the existing database, install Admin dashboard, Operations dashboard and
   Export once by hand. `auto_install` fires only when a dependency installs in the
   same operation.
2. Browser check on the Odoo.sh staging build.
3. ERP runs against the restored database: `make import-erp` and a replay, a dry
   run of `make import-erp-material-profiles`, then an applied run and a replay.
   Since #647, the bare commands target Odoo.sh production (permit required, `DRY`
   refused); a dry run goes through the verified test-clone path.

## 5. Open items carried forward

| Item                                                                                                                               | Where                              |
| ---------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------- |
| Matching must consider profiles on companies as well as sites                                                                      | `cryptoxdog/IB-Odoo_19` issue #650 |
| Relocate the loader out of `plasticos_transaction` (candidate `plasticos_partner_import`)                                          | issue #661                         |
| Phrase-sheet gaps seen in review ("LDPE Film Grade B" has no grade letter, "Repro" not captured, "Gowns" unmapped); no issue filed | operator decision                  |
| A "thin classification" report in the loader dry run was proposed and not decided                                                  | operator decision                  |
| `LICENSE` is not registered in `ops/config/root-file-protection.json`; the validator fails on it for every branch                  | no issue filed                     |
| `tests/test_no_campaign_file_dependency.py` fails on `Staging` because of `tests/test_campaign_pack_validator.py` (PR #593)        | no issue filed                     |
| Lane C reported a HIGH audit warning at `linda_approval.py:606`; the CTO did not verify it                                         | UNVERIFIED, no issue filed         |
| `make runtime-bootstrap` does not provide pgvector (see friction F1)                                                               | no issue filed                     |
| Rename of the "Create Intake" button was raised and not decided                                                                    | operator decision                  |

## 6. Pool record

All three sessions were launched in one bootstrap sitting with
`Quantum-L9/Cursor-Governance` as session source and are archived.

| Slot | Session                            | Lanes                                                         | PRs owned        | State at close |
| ---- | ---------------------------------- | ------------------------------------------------------------- | ---------------- | -------------- |
| A    | `session_013kCcgKAXzKbYu8h5j83L6P` | ERP source and vocabulary; permit phase; menus; #647 revision | #652, #654, #656 | archived       |
| B    | `session_013kCcgKkkHQNcX3pnY9UmSk` | Loader; dashboard and Export auto-install                     | #655, #658, #660 | archived       |
| C    | `session_013kCcgKMej4RVB26vMdGFXJ` | Law and docs; attachment viewer; Pipeline tiles               | #653, #657, #659 | archived       |

No successor CTO was named, so no `CTO TRANSFER` was sent. Slot A's last turn ended
on the account's weekly usage limit after #647 was already green.
