# CWD-1 — test_campaign_run_creates_events_jsonl fails when pytest starts in the tests directory

Campaign `scu-2026-12-governance` · lane `CWD-1` · base `origin/main@c8acc466998b12b45433f4746f2f41ea932d1fed`.
Coding-agent mode was ACTIVE (`l9.projection/coding-agent-execution@1`, ADMITTED_AND_CURRENT,
bundle `@acbd296b0714`, authority main `6205548`).

## Reproduction on main (`c8acc46`)

```bash
T=environment/program-execution/scripts/tests
K="test_run_campaign.py::RunCampaignTests::test_campaign_run_creates_events_jsonl"
.venv/bin/python -m pytest -q "$T/$K" -p no:cacheprovider                    # repo root: 1 passed
(cd "$T" && ../../../../.venv/bin/python -m pytest -q "$K" -p no:cacheprovider)  # tests dir: 1 failed
```

The tests-directory run fails at `test_run_campaign.py:2561`:

```
>           self.assertEqual(summary["failure_counts"], {})
E           AssertionError: {'PE_OUTCOME_PUBLISH_FAILED': {'count': 2, ...}} != {}
campaign: generated-data publication failed for TASK-001: No module named 'environment.agents'
campaign: generated-data publication failed for TASK-002: No module named 'environment.agents'
```

`publish_task_outcome` (`run_campaign.py:4775-4798`) deliberately swallows the error and
records `PE_OUTCOME_PUBLISH_FAILED`. The traceback of the swallowed exception is:

```
run_campaign.py:4737           publisher.publish(...)
outcome_publisher.py:73        ingress = self._load_ingress()
outcome_publisher.py:31        spec.loader.exec_module(module)        # ingest.py
ingest.py:41                   ingress_receipts = _load_ingress_receipts()
ingest.py:37                   spec.loader.exec_module(module)        # receipts.py
receipts.py:18                 from environment.agents.runtime_paths import (...)
ModuleNotFoundError: No module named 'environment.agents'
```

## The cwd-relative resolution site

`environment/agents/generated-data/ingress/receipts.py:14-16` at `c8acc46`:

```python
_REPO = Path(__file__).resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))
```

For `environment/agents/generated-data/ingress/receipts.py`, `parents[3]` is `<repo>/environment`,
not the repository root. Indexed from the file: `[0]` `ingress`, `[1]` `generated-data`,
`[2]` `agents`, `[3]` `environment`. The guard therefore puts `<repo>/environment` on
`sys.path`, and the `environment.agents` import that follows has no repository root to resolve
against.

Its sibling `ingest.py:45` gets this right, because it indexes from the directory
(`_HERE = Path(__file__).resolve().parent`), and `_HERE.parents[3]` is the repository root. But
`ingest.py` loads `receipts.py` at line 41, before its own guard at line 45.

```bash
python3 -c "from pathlib import Path
print(Path('environment/agents/generated-data/ingress/receipts.py').resolve().parents[3])        # <repo>/environment
print(Path('environment/agents/generated-data/ingress/ingest.py').resolve().parent.parents[3])   # <repo>"
```

The import succeeds from the repository root only because pytest and `python -m` put the cwd on
`sys.path`, and that cwd is the repository root. From any other cwd, `sys.path` holds no
repository root.

`environment/program-execution/environment/` also makes `environment` a namespace package. That
portion, added when `run_campaign.py` appends the Program Execution root, is what `environment`
resolves to in the failing run. It holds no `agents`.

Corroboration: with the repository root put on the path explicitly, the same test passes from the
tests directory.

```bash
(cd "$T" && PYTHONPATH="$PWD/../../../.." ../../../../.venv/bin/python -m pytest -q "$K")       # 1 passed
```

The offset has been in place since `receipts.py` was added (`c11d80e4`, 2026-08-11).

## Classification (rules/95)

**Product defect.** `receipts.py` resolves the repository root one level too shallow, so its
import of `environment.agents` succeeds only when the process cwd supplies the repository root.

It is not:
- a **test defect**: the test asserts the documented contract, that publication succeeds with
  `failure_counts == {}`;
- a **fixture defect**: the fixture builds a valid host repository;
- an **environment defect**: the dependency resolves deterministically from the code's own
  location.

`run_campaign.py` does not resolve anything relative to the cwd on this path. It loads the
publisher and passes `GOV_ROOT` (`run_campaign.py:44`, derived from `__file__`).

## Narrowest true fix

`receipts.py:14`: `parents[3]` → `parents[4]`. That one index is the whole repair. No change to
`run_campaign.py`, the test, or the publication behaviour. Patching `sys.path` from
`run_campaign.py` would mask the defect for one caller and leave `receipts.py` wrong for every
other importer, so it is not the fix.

The CTO widened the write paths to this one line (CTO ANSWER CWD-1), and the fix is applied on
this branch. `receipts.py` and `ingest.py` now resolve the same repository root:
`receipts.py:14` uses `Path(__file__).resolve().parents[4]`, and `ingest.py:45` uses
`Path(__file__).resolve().parent.parents[3]`. One shared expectation pins this: the reproducer's
`test_receipts_and_ingest_resolve_the_same_repository_root` asserts that both modules' `_REPO`
equal the repository root.

## Reproducer

`environment/program-execution/scripts/tests/test_run_campaign_cwd_independence.py`, 2 tests. It
loads the ingress exactly as `publish_task_outcome` does (`OutcomePublisher._load_ingress`). It
runs in a fresh interpreter with no `PYTHONPATH` and only the Program Execution root on
`sys.path`, as `run_campaign.py` adds it. Its cwd is first a temporary directory outside the
repository, then the tests directory. The verdict therefore does not depend on where pytest was
started.

The reproducer has three tests: the two cwd tests, plus the shared-root expectation added with
the fix.

| Run | main `c8acc46` | this branch |
|---|---|---|
| reproducer, pytest from repo root | 2 failed (`ModuleNotFoundError: No module named 'environment.agents'`) | 3 passed |
| reproducer, pytest from tests dir | 2 failed | 3 passed |
| `test_campaign_run_creates_events_jsonl`, from repo root | passed | passed |
| `test_campaign_run_creates_events_jsonl`, from tests dir | **failed** (`failure_counts` = `PE_OUTCOME_PUBLISH_FAILED` ×2) | passed |
| `test_run_campaign.py` + `test_run_campaign_repairs.py` + generated-data ingress tests (`test_receipt_paths.py`, `test_pipeline_import_order.py`, `test_ingress_receipt_contract.py`), from repo root | — | 200 passed, 21 subtests passed |

```bash
T=environment/program-execution/scripts/tests
K="test_run_campaign.py::RunCampaignTests::test_campaign_run_creates_events_jsonl"
.venv/bin/python -m pytest -q "$T/test_run_campaign_cwd_independence.py" "$T/$K"
(cd "$T" && ../../../../.venv/bin/python -m pytest -q test_run_campaign_cwd_independence.py "$K")
```

`test_campaign_run_creates_events_jsonl` keeps every assertion. Nothing is skipped or weakened.
