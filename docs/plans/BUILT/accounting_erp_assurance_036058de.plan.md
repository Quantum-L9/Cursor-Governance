---
name: Accounting ERP assurance
overview: Add one bounded set of accounting and ERP-import runtime tests on the existing
  nightly Enterprise lane and PR-fast lane, and close both payment-term resolvers
  so a duplicate, cached, or other-company term cannot be chosen silently. No new
  workflow, addon, or cutover-rehearsal command. This is automated assurance, not
  CieTrade-to-Odoo financial parity.
todos:
- id: resolver
  content: Company-scope both payment-term searches, key the vendor-bill cache by
    company and name, and do not overwrite a correct assignment on an ambiguous replay.
    Bump partner_import and transaction PATCH.
  status: completed
- id: orm-accounting
  content: Add accounting TransactionCase tests that prove journal-line schedules,
    allowed-company isolation, posted-entry preservation, and a preconditioned synthetic
    upgrade.
  status: completed
- id: orm-import
  content: Cover both resolvers for duplicates, unknown names, cross-company cache
    isolation, DueDate fallback, and replay. Add partner-validator TransactionCases
    and extend worksheet bills.
  status: completed
- id: commit-boundary
  content: Run import_erp_shell.py on a disposable clone with synthetic input only
    at ERP_PAYLOAD_ROOT. Compare its real receipt to a second connection. Leave the
    production permit path unverified.
  status: completed
- id: nightly-registry
  content: Register ORM methods, add the registry to NIGHTLY_HARNESS_INPUTS, make
    the wiring contract a mandatory adversarial test, and fail closed on missing,
    skipped, or wrong-revision clone receipts.
  status: completed
- id: password
  content: Assert captured wrapper status and blocked success, plus local and remote
    credential-file cleanup and mode 0600. Do not treat GNU Make exit 2 as proof.
  status: completed
isProject: false
built: true
status: built
---

# Accounting and ERP import runtime assurance

One change set. Existing modules, fixtures, and the nightly Enterprise receipt. No new addon, workflow, or `make campaign`. The promotion rehearsal stays `make import-erp` only. These tests are automated accounting and import assurance. They are not CieTrade-to-Odoo financial parity; that stays an acceptance obligation of the cutover rehearsal.

Audit corrections below are binding. The earlier decisions stay: both resolvers, a second database connection, the mailbox shim stays until Production matches Staging, and no false BRS or `FIN-01` / `FIN-02` binding.

## What is already true

- [plasticos_accounting/__manifest__.py](plasticos_accounting/__manifest__.py) is `19.0.1.6.4`, `auto_install`, data files only. There is no `tests/` package.
- [plasticos_accounting/data/payment_terms.xml](plasticos_accounting/data/payment_terms.xml) has **12** terms inside `noupdate="1"`. The README still says nine. Net 10/15/30/45/60, three early-discount terms, COD, Prepayment (`plasticos_payment_term_prepaid`), Wire Against Docs (100% / 0 days), and `50% Down / 50% Net 30` (50% now, 50% at 30 days).
- [plasticos_accounting/data/accounts.xml](plasticos_accounting/data/accounts.xml) has **58** accounts, `noupdate="0"`, no `company_ids` in XML. Odoo 19 defaults `company_ids` to the installing company. `40050` is Sales Income / `income`. `50100` is Material Cost / `expense_direct_cost`. `50200` is Freight Cost / `expense_direct_cost`.
- [plasticos_accounting/migrations/19.0.1.6.4/post-migrate.py](plasticos_accounting/migrations/19.0.1.6.4/post-migrate.py) renames `Prepaid` to `Prepayment` on that same XML id only when the name is exactly `Prepaid`. It leaves every other name alone and creates nothing.
- [plasticos_accounting/__init__.py](plasticos_accounting/__init__.py) `pre_init_hook` sets PostgreSQL `DEFAULT 'no'` on `account_account.create_asset` only when the column exists. It does not update existing rows.
- Odoo 19 `account.payment.term._compute_terms` puts the remainder on the last installment, so a 50/50 term already sums to an odd-cent total. No payment-term XML edit is expected. The proof is the invoice's receivable or payable lines, not the helper alone.
- CieTrade aliases live in [plasticos_partner_import/erp/mapping.py](plasticos_partner_import/erp/mapping.py) `PAYMENT_TERM_NAME_BY_ERP`. Both resolvers search `[("name", "=", name)], limit=1` with no company: [erp_import_service.py](plasticos_partner_import/models/erp_import_service.py) `_resolve_payment_term` and [native_document_import.py](plasticos_transaction/models/native_document_import.py) `_payment_term`. Unknown non-empty names record an anomaly and create nothing. Empty names assign nothing.
- The vendor-bill cache is `context["payment_term_cache"]` keyed by the term name alone (`native_document_import.py` around the `setdefault` call). A company filter on the search does not stop a later company from reusing that cached id.
- When no term id is returned, [vendor_bill_due_terms](plasticos_partner_import/erp/native_orders.py) writes the header `DueDate` and clears `invoice_payment_term_id` so the partner default does not replace it. An ambiguous vendor-bill term must keep that fallback on a new bill.
- [validate_partner_layer.py](plasticos_partner_import/scripts/validate_partner_layer.py) `check_roles` already treats `accounting@` as the company mailbox. [import_erp_shell.py](plasticos_partner_import/scripts/import_erp_shell.py) `_use_mailbox_role_check` only rewrites the old "is missing AR/AP" failure, so on this tree it is a no-op. **Leave the shim in place.**
- [tests/test_erp_production_permit.py](tests/test_erp_production_permit.py) and [tests/test_makefile_erp_password.py](tests/test_makefile_erp_password.py) stay. Do not recreate them.
- `TransactionCase` neuters `cr.commit()`. Commit durability needs `import_erp_shell.py` `main()` on a disposable clone and a second PostgreSQL connection. Agents do not run `make test-module` or `make test-odoo`.
- No retained prior-version database exists in this repo. The migration reads a closed set of properties: module version below `19.0.1.6.4`, `ir.model.data` for `plasticos_accounting.plasticos_payment_term_prepaid`, `name == "Prepaid"`, and `noupdate` so the data file does not rename the row itself.

## Resolver fix

In both `_resolve_payment_term` and `_payment_term`:

- Consider only terms with `company_id` false or equal to the importing company. A term owned by another company must not match.
- If more than one visible term has that name, do not use `limit=1`. Record the existing anomaly.
- On a **new** partner or bill, assign no term. A new vendor bill still falls back through `vendor_bill_due_terms`: header `DueDate` is written and the partner's default term is not applied.
- On a **replay**, an ambiguous or cross-company result must not write the field. A partner that already points at the seeded term keeps it. A bill that already has the correct term keeps it. Do not clear it and do not substitute another company's term or a default.
- Key `payment_term_cache` by `(company_id, canonical_name)`. A result cached for one company must not be returned to another.
- Never `create` a term. The AST contract in [tests/test_erp_import_contract.py](tests/test_erp_import_contract.py) stays.

This is model code. Bump PATCH only: `plasticos_partner_import` `19.0.2.10.50` → `19.0.2.10.51`, `plasticos_transaction` `19.0.2.4.38` → `19.0.2.4.39`, plus each module README `module_version`. `plasticos_accounting` stays `19.0.1.6.4` unless a later test forces a seed change.

## Tests that use the Odoo ORM

Tag every class `@tagged("post_install", "-at_install")`, same as [test_erp_worksheet_import.py](plasticos_transaction/tests/test_erp_worksheet_import.py). Import each ORM file from that addon's `tests/__init__.py`.

**[plasticos_accounting/tests/test_payment_terms.py](plasticos_accounting/tests/test_payment_terms.py)** — new package `tests/__init__.py`.

Create a real customer invoice or vendor bill and read the receivable or payable `account.move.line` rows. Assert `date_maturity` and the line amounts. `_compute_terms` may cross-check the schedule. It is not the assertion.

- All 12 XML ids resolve, each name once.
- Net 10/15/30/45/60: maturity is the invoice date plus those days, and the open line amount is the invoice total.
- Prepayment, COD, and Wire Against Docs: 100% due on the invoice date.
- A $10,000 invoice on `50% Down / 50% Net 30`: one line of $5,000 dated the invoice date and one of $5,000 dated 30 days later.
- Early discount terms: 2% / 10 days, 1% / 10 days, 1% / 15 days; discount deadline is invoice date plus discount days; undiscounted maturity stays 30 or 45 days.
- Odd-cent totals (`100.01`, `10.01`, `0.01`) on the split term: the journal-line amounts sum to the invoice total.
- Loading the seed again does not add a second `ir.model.data` row or a second term.

**[plasticos_accounting/tests/test_chart_of_accounts.py](plasticos_accounting/tests/test_chart_of_accounts.py)**

The expectation is a handwritten table in the test module: XML id, code, name, `account_type`, and statement class. The test must not open `accounts.xml`. Statement classes, owned by the test:

- `income` → profit and loss, revenue (`40050` Sales Income)
- `income_other` → profit and loss, other income (`40075`)
- `expense_direct_cost` → profit and loss, cost of goods sold (`50100` Material Cost, `50200` Freight Cost, `50700`)
- `expense` on 62xxx–69xxx → operating expense; `expense` on 70xxx → tax expense
- `expense_other` → other expense (`80000`)
- no seeded account is asset, liability, equity, receivable, or payable

Also: 58 XML ids resolve; codes are unique in the installing company; `50200` is a different record from `50100`.

Company isolation uses a user whose `company_ids` and `allowed_company_ids` are only the second company. `with_company()` alone is not the proof. That user cannot search or read the seeded codes. The installing company, with `allowed_company_ids` restricted to itself, still can. `company_ids` on each seeded account is only the installing company.

Upgrade preservation uses one **posted** balanced journal entry that debits `50100` and credits `40050`. After the data file is reloaded: the same database ids, the same XML ids, the same `account.move.line.account_id` values, and the same debits, credits, balances, and amounts. The move stays posted. Account names may refresh because the file is `noupdate="0"`.

**[plasticos_accounting/tests/test_payment_term_migration.py](plasticos_accounting/tests/test_payment_term_migration.py)**

Call `migrate(cr, version)` on a row renamed back to `Prepaid`: name becomes `Prepayment`, database id and XML id stay, a partner `property_supplier_payment_term_id` and an invoice `invoice_payment_term_id` still point at that id. A second call writes nothing. A custom name is left alone. If the XML id is missing, the migration creates no term. `odoo.modules.migration.MigrationManager` must list `19.0.1.6.4/post-migrate.py` when the installed version is `19.0.1.6.3`.

That direct call is not an upgrade. There is no historical database fixture to restore. The nightly clone is a **synthetic** upgrade, and it is accepted only because the migration's reads are the closed set above. Before `-u`, the clone step must assert every one of those properties and fail if any is missing. It must not report a historical upgrade.

On the existing nightly job, clone the admitted fixture to a throwaway database and set, then assert:

- `ir_module_module.latest_version` for `plasticos_accounting` is `19.0.1.6.3`
- `ir.model.data` for `plasticos_accounting.plasticos_payment_term_prepaid` points at the existing row
- that row's name is exactly `Prepaid`
- the XML id is `noupdate`, so loading `payment_terms.xml` would not itself rename it
- a partner and an invoice already reference that database id

Then run `odoo -u plasticos_accounting --stop-after-init`. Assert the name is `Prepayment`, the database id and XML id are unchanged, and those partner and invoice foreign keys still point at it. Drop only that clone. Write a receipt that names this as a synthetic preconditioned upgrade, includes the checkout SHA, and fails the job on a missing or mismatched receipt.

**[plasticos_accounting/tests/test_install_hook.py](plasticos_accounting/tests/test_install_hook.py)**

PostgreSQL DDL rolls back with the test transaction. Rename `create_asset` away, call `pre_init_hook`, and assert it returns cleanly. With the column present, the catalog default is `'no'`. Call the hook again and assert an existing non-default `create_asset` value is unchanged. The 58 seeded accounts exist in this post-install database, which nightly builds from an empty template, so that existence check is the full-install assertion. Do not add an install-smoke assertion.

**[plasticos_partner_import/tests/test_erp_payment_terms.py](plasticos_partner_import/tests/test_erp_payment_terms.py)** and the vendor-bill path in [test_erp_worksheet_import.py](plasticos_transaction/tests/test_erp_worksheet_import.py).

Exercise **both** resolvers, not only the partner importer. Successful resolution is not enough.

- Exact CieTrade names land on the seeded record (`Net 10`, `Prepayment` via `plasticos_payment_term_prepaid`, `Wire Against Docs`, `Net 30`).
- All nine aliases in `PAYMENT_TERM_NAME_BY_ERP` land on the intended seeded term.
- An unknown name creates no term and records one anomaly. The company is still saved. A new vendor bill gets the header `DueDate` and no term.
- An empty term assigns nothing and records no anomaly.
- A same-named term on another company is not selected. Two visible terms with the same name assign nothing and record an anomaly. On a new bill, that ambiguity uses the header `DueDate` and does not apply the partner default.
- Resolve the same name for company A, then for company B, in one import context. The cache must not return A's term to B.
- Replay: a partner or bill that already has the seeded term keeps it when the name is now ambiguous. The import must not clear it and must not write a different term.
- Importing the same counterparty again does not create a term.

Worksheet amounts: a bill whose `APTerms` is `1% 10 Net 30` uses the seeded term and its payable `date_maturity` is the invoice date plus 30 days. `Wire On Documents` is due on the invoice date. The bill line amount stays the historical source amount.

**[plasticos_partner_import/tests/test_partner_layer_validation.py](plasticos_partner_import/tests/test_partner_layer_validation.py)**

Build real partners and call `validate` / `check_roles` with a payload that covers the sample CpID. Expectations stay in [partner_layer_expectations.json](plasticos_partner_import/scripts/partner_layer_expectations.json).

- Mailbox on the company email: pass.
- A person named `accounting` under that company: fail.
- `AR/AP` on an unrelated person child: fail.
- A sampled contact or site under the wrong company: fail.
- A covered counterparty with no imported company: fail.
- A payload that does not include that CpID: no failure from those samples.
- `res.partner` count different from `plasticos_partner_import.partner_count_after_contacts`: fail.
- `LayerRejected` is not reported as a successful stage.
- `_use_mailbox_role_check` does not add or remove failures when the current validator runs.

## Commit-boundary proof

[plasticos_partner_import/tests/test_erp_import_runtime.py](plasticos_partner_import/tests/test_erp_import_runtime.py) is **not** imported from `tests/__init__.py`. The nightly job runs it on a second disposable clone by executing [import_erp_shell.py](plasticos_partner_import/scripts/import_erp_shell.py) `main()`. The test must not reimplement the driver, the validator, the commit, the rollback, or the witness.

Synthetic rows enter only through the existing source boundary: `ERP_PAYLOAD_ROOT` pointing at a tiny statement payload that [reader.load_payload](plasticos_partner_import/erp/reader.py) already accepts. Two companies, their sites and contacts, one sale, one vendor bill, one rejected row. No production SQL Server and no frozen bulk grid.

A second PostgreSQL connection reads committed rows. The proof is the driver's own summary and verdict files compared with those rows.

- Partner phase completes through `main()`: companies, sites, and contacts are visible to the second connection, and the emitted receipt matches those rows.
- A validator failure **before** the partner commit leaves the second connection with no partial business rows. The process is not a successful completion, and the receipt says that stage failed.
- After the partner commit and **before** commercial completion, stop or fail the run. Partner rows remain. Orders, invoices, and bills are absent. The receipt describes the committed partner work and does not describe commercial documents as committed.
- A later commercial run reuses those partners and does not insert a second company.
- Replay through `main()` does not duplicate partners, orders, invoices, or bills.
- Counts and amounts equal the fixture, including the reported rejection. The summary still balances `records_seen` with created, updated, unchanged, and rejected.

Do not add a production-permit bypass. The clone run sets no `ERP_PRODUCTION_PERMIT`. The permit consume-and-witness path stays covered by [tests/test_erp_production_permit.py](tests/test_erp_production_permit.py) and is **unverified** on this clone. The runtime receipt must say that, not simulate a permit success.

The clone step writes its own receipt: checkout SHA, driver exit, and the assertion outcome. A missing receipt, a failed run, or a receipt for another SHA fails the nightly job.

## Password file

Extend [tests/test_makefile_erp_password.py](tests/test_makefile_erp_password.py). GNU Make returns exit 2 when a recipe fails, so Make's exit code alone does not prove the wrapper status was forwarded.

The stub records the wrapper status the recipe captured (`status=$?` in the import-erp recipe). Assert that recorded status, not Make's process code. Use a status other than 2, such as 17, so Make's generic 2 cannot satisfy it. On that failure the recipe must not print `ERP import exit 0`, must not treat the summary as a successful copy, and must not take the success-only cleanup that follows a zero status.

Both the local temp env file and the remote `$work/env` are in scope. The current recipe already traps the local file and removes the remote file on the normal path (`Makefile` around the `mktemp` / `chmod 600` / `rm -f` lines).

- Successful import: both files are gone.
- Importer failure: both files are gone, and success output is absent.
- SCP failure while sending the env file: the local file is gone; a remote env file is removed if one was created.
- SSH interruption: the local file is gone; remote cleanup is attempted. If it does not succeed, the recipe reports the unresolved remote path. Today `rm -f ... || true` swallows that failure. Extend only that report. Do not rewrite the target.
- Permissions before use: local `0600` and remote `0600`.
- The password is absent from the summary, verdict, and audit JSON.

## Fail-closed registration

Do not add a BRS/ADR witness. [ci/check_brs_adr_contracts.py](ci/check_brs_adr_contracts.py) only accepts Logistics and Documents case ids plus ADR-130 and ADR-135. Accounting is outside that inventory.

Do not mark [ci/audit_regressions.json](ci/audit_regressions.json) `BOUND`. `FIN-01` and `FIN-02` are different defects. A bound row would claim those oracles are proven.

[ci/verify_enterprise_receipt.py](ci/verify_enterprise_receipt.py) `load_required` currently rejects every filename other than the BRS bindings and the audit registry. Teach it [ci/runtime_assurance_methods.json](ci/runtime_assurance_methods.json): a non-empty list of `{file, class, test}` for every new ORM method, including the worksheet methods. Reject an empty list, a missing key, a malformed entry, and any required method that is `SKIPPED` or `NOT_OBSERVED`. Add one `--require-methods` argument on the existing nightly job. Update [tests/test_enterprise_receipt_contract.py](tests/test_enterprise_receipt_contract.py).

Add `ci/runtime_assurance_methods.json` to `NIGHTLY_HARNESS_INPUTS` in [ci/nightly_enterprise_scope.py](ci/nightly_enterprise_scope.py), so a registry-only change still selects the nightly run. Update [tests/test_nightly_enterprise_scope.py](tests/test_nightly_enterprise_scope.py) if it pins that tuple.

The wiring contract is a new `tests/test_*.py` module with `pytestmark = pytest.mark.adversarial_contract`, and its path is added to `REQUIRED_MARKER_MODULES` in [ci/pr_fast_scope.py](ci/pr_fast_scope.py). `missing_mandatory_markers` then fails if the file or the marker disappears, and `pytest -m adversarial_contract` runs it on every PR. It is not a scoped test that a docs-only diff can skip.

That module, together with the receipt-contract tests, includes these negative controls:

- A required ORM test file deleted, or no longer imported from the addon `tests/__init__.py`: fail.
- An entry removed from `ci/runtime_assurance_methods.json`: fail.
- A required method reported `SKIPPED` or `NOT_OBSERVED`: fail.
- The upgrade clone step or the `import_erp_shell.py` clone step omitted from [nightly-enterprise-runtime.yml](.github/workflows/nightly-enterprise-runtime.yml): fail.
- Either clone receipt missing, failed, or stamped with another checkout SHA: fail.
- `test_erp_import_runtime.py` imported from an addon `tests/__init__.py`: fail, because `TransactionCase` would hide the commit.

ORM methods that do not run still fail the nightly Enterprise log receipt. The two clone receipts are separate evidence. The ORM log does not prove them.

```mermaid
flowchart LR
  prFast[PR-fast adversarial wiring]
  nightly[Nightly Enterprise PostgreSQL 16]
  prFast --> password[Password and resolver contract]
  prFast --> negative[Deleted skipped and wrong SHA controls]
  nightly --> orm[TransactionCase schedules chart terms validator]
  nightly --> upgrade[Synthetic upgrade clone receipt]
  nightly --> driver[import_erp_shell on a second connection]
```

## Out of scope

- Deleting `_use_mailbox_role_check`.
- Expanding [skills/plasticos-branch-promotion-rehearsal](skills/plasticos-branch-promotion-rehearsal).
- Recreating production-permit or layer-gate tests.
- A production safety bypass so the permit path can run on the clone.
- A new addon, workflow, test framework, or full `pytest tests/` run on pull requests.
- An accounting redesign.
- `make test-module`, `make test-odoo`, `make update-all`, or a Production import.
- Claiming CieTrade-to-Odoo financial parity.

## Local checks

`ruff check` and `ruff format` on the edited Python. `pytest` on the pure-Python files only: the password extension, the receipt-contract update, the nightly-scope update, and the adversarial wiring test. ORM behavior and both clone receipts belong to the nightly job, not a local Enterprise run.

## Build evidence (auto)

- detected_at: `2026-11-26T17:29:56Z`
- conversation_id: `6eb3a1c3-f01a-43e0-add5-b7af4aa359c8`
- generation_id: `08d028fe-707e-45f9-b6b7-19b93cdf2df8`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/6eb3a1c3-f01a-43e0-add5-b7af4aa359c8/6eb3a1c3-f01a-43e0-add5-b7af4aa359c8.jsonl`
- todos at build time:
- `resolver`: completed
- `orm-accounting`: completed
- `orm-import`: completed
- `commit-boundary`: completed
- `nightly-registry`: completed
- `password`: completed

