I repeated the T-PROBE receipt independently and every item matches the original: 49 of 49 fixture positives detected with the correct canonical ids, held-out and decoy sources at 0, the pytest witness at 6 passed and 0 skipped, and two runs identical. The receipt is at `/tmp/claude-0/s/048483252644/scratchpad/T-PROBE-REPEAT-RECEIPT.md` and is not committed. It records observations only; it does not admit T01/T02 or accept the class (L9-EVIDENCE-001, L9-PROMOTION-001).

CTO-STATUS: coding-agent mode `{"mode":"ACTIVE","blockers":[],"projection":"l9.projection/coding-agent-execution@1","status":"ADMITTED_AND_CURRENT","bundle":"acbd296b0714","authority":".github origin/main 575ed15e5345, non-shallow"}`. I read all three views (authority_model, contracts, invariants). The ones that apply here are L9-EVIDENCE-001, L9-ASSURANCE-001 and L9-PROMOTION-001.

# T-PROBE independent repeat (D23) — CI-CONSTELLATION v4, amendment A3

**Verdict: MATCH.** No result differs from `evidence/T-PROBE-RECEIPT-2026-12-04.md`. I wrote my own probe and my own held-out sources, and compared only after my runs.

## Identity
| Item | Value |
|---|---|
| Base | `e9407b71054eca7d2c1c2fdef9e63e6dbf268a02`, from `git fetch --depth 1 origin <sha>` (FETCH_HEAD equal) and `git archive` into scratch |
| Semgrep pin | `L9_SEMGREP_VERSION: '1.186.0'` at `.github/workflows/l9-self-ci.yml:395`. `ci.yml:85-97` installs it in a separate venv. |
| Semgrep used | 1.186.0, in its own `semgrep-venv/` |
| SDK runtime | `venv/` built from `requirements-ci.txt`, Python 3.13.18 |

## Commands
| # | Command | Exit |
|---|---|---|
| 1 | read-only `git clone --depth 1` of l9-ci-sdk | 0 |
| 2 | fetch base SHA, then `git archive` to scratch | 0 / 0 |
| 3 | `uv pip install -r requirements-ci.txt` into `venv/` | 0 |
| 4 | `uv pip install semgrep==1.186.0` into `semgrep-venv/`; `--version` prints 1.186.0 | 0 / 0 |
| 5 | one-env dry run (requirements-ci plus semgrep 1.186.0) | 1: unsatisfiable. Semgrep needs `jsonschema<4.26.dev0`; the SDK pins `==4.26.0` |
| 6 | `repeat_probe.py`, runs 1 and 2 (first decoy) | 0, 0 |
| 7 | `repeat_probe.py`, runs 3 and 4 (pure decoy, final) | 0, 0 |
| 8 | `pytest -q -rs -p no:cacheprovider tests/rulesets/test_semgrep_rule_fixtures.py` (pinned semgrep on PATH) | 0: **6 passed, 0 skipped** |
| 9 | `semgrep --test --config l9_ci/rulesets/semgrep/python tests/fixtures/semgrep/rules/python` | 0: 17/17 |
| 10 | `be_probe.py`, two runs | 0, 0 |

Before runs 1–2, two attempts failed in my own script, not in the product: `python -I` dropped PYTHONPATH, and I used a wrong attribute name (`SourceLocation.path`).

## How the probe ran
Each run went through the public path: `SemgrepProvider.execute` (with `--metrics=off --disable-nosem --config l9-routing.yml` and every file as an explicit target), then `import_report`, `validate_report_shape`, `normalize(required=True)`, and `resolve_rule_identity(trusted_canonical_rule_id=finding.canonical_rule_id, identity_map=None)`.

For runs 3 and 4:
- semgrep exit 0, 0 report-shape errors, 0 normalize failures.
- Coverage `complete`, 7 of 7 considered files analyzed, out of 8 declared targets.
- All 50 findings resolve with status `trusted_metadata`.
- 0 identity mismatches: for every finding, its canonical id, the resolver's result and the rule's declared `l9.canonical_rule_id` agree.

## Per-target results (runs 3 and 4 identical)
| Target | Expected | Detected | Missed | Unexpected | By canonical id |
|---|---|---|---|---|---|
| `l9-routing.py` | 40 | 40 | 0 | 0 | 001:8, 002:10, 003:6, 004:16 |
| `l9-routing.pyfixture` (explicit target) | 9 | **0** | 9 | 0 | never scanned, while coverage still says `complete` (R1) |
| the same bytes saved as `.py` | 9 | 9 | 0 | 0 | 003:4, 004:5 |
| **Fixture total** | **49** | **49** | 0 | 0 | **001:8, 002:10, 003:10, 004:21** |
| held-out good: GateClient dispatch, third-party HTTP | 0 | – | – | 0 | – |
| held-out good: FastAPI inbound `/v1/execute`, `GATE_URL` read from env | 0 | – | – | 0 | – |
| held-out unrelated: dataclass arithmetic | 0 | – | – | 0 | – |
| decoy: `L9_CANDIDATE_` literals in a comment and in strings | 0 | – | – | **0** | – |

**Decoy correction (my mistake, now fixed):** in runs 1 and 2 my decoy also contained the prose string `"requests.post('http://peer:8000/v1/execute') ..."`. AST-ROUTING-003 flagged that URL, not the marker. I moved the string into a separate observation file. The pure-marker decoy gives 0, and the observation file gives 1 AST-ROUTING-003 finding. I'm calling that R6: a new precision question for the SDK owner, similar in kind to the original receipt's R3.

**Run identity:** runs 3 and 4 produced byte-identical findings. The sha256 of the sorted findings JSON is `98466df554ade0a41c53b77cc2df25373ca14518b9dfa2f48c5c5c058a16f892` for both. Runs 1 and 2 were also identical to each other.

## Optional broad-except check (R2): confirmed
- Detected, with canonical id `L9-PYTHON-BROAD-EXCEPT` (status `trusted_metadata`): bare `except:` and `except Exception:`.
- Missed: `except Exception as e:`, `except BaseException:` and `except (Exception, KeyError):`.
- Correctly silent: `except ValueError`, `except (KeyError, IndexError) as err`, and a string decoy containing `except Exception:` and an `L9_CANDIDATE_` literal.
- Two runs gave identical results.

## MATCH / MISMATCH by item
| Item | Original | Repeat | Verdict |
|---|---|---|---|
| T01 evaluator control: canonical findings | 49 | 49 | MATCH |
| Per-id counts 001/002/003/004 | 8/10/10/21 | 8/10/10/21 | MATCH |
| Split, `.py` fixture | 40 (8/10/6/16) | 40 (8/10/6/16) | MATCH |
| Split, `.pyfixture` saved as `.py` | 9 (003:4, 004:5) | 9 (003:4, 004:5) | MATCH |
| Identity agrees, status `trusted_metadata` | 49/49 | 49/49 | MATCH |
| R1: explicit `.pyfixture` not scanned, coverage still `complete` | yes | yes | MATCH |
| T02 evaluator-control half: good, unrelated and decoy give 0 | 0 | 0 | MATCH |
| Two runs identical | yes | yes | MATCH |
| pytest witness | 6 passed, 0 skipped | 6 passed, 0 skipped | MATCH |
| One-env jsonschema conflict | yes | yes | MATCH |
| R2 recall gap | yes | yes | MATCH |

The only differences are in method: my held-out sources are my own, I also ran the native `semgrep --test` gate, and I added R6.

Not repeated, because they are outside this brief: the fleet, CEG and EIE scans, and the attribution to failed run `47301120016`. Those are UNKNOWN for this repeat.

## Acceptance (proposed only; the owner promotes)
- **T01:** the evaluator-control part is now independently repeated. It still needs the SDK owner to accept `L9-PYTHON-BROAD-EXCEPT` as the class.
- **T02:** the evaluator-control half is repeated. The placeholder-refusal half is still NOT_RUN; it belongs to INT-EMIT / K.
- **T03:** still BLOCKED on I-READBACK.

## Stand-down
- **Close repair:** `repair-write` ran for the earlier session flagged at SessionStart (CLOSE_GAP), id `e98ef653-c638-4517-bd50-137d524bfd8d`. It exited 0. The continuation came back `relayed`, not written: it is queued for the hosted memory transport, and the Stop hook drains that queue. So the close is not yet confirmed as landed.
- **End-session briefs: NOT delivered.** `session_debt.py handoff` requires `--pr`, and `/end-session` produces handoffs only after a publication. This read-only lane published nothing, and I did not invent a PR number. Friction `tprobe-readonly-scratch-write-gate` is recorded in the debt ledger: a hook blocked writing my probe script to the scratchpad until I turned coding-agent mode on, in this read-only lane.
- **Archive check:** clean. The Cursor-Governance tree has no dirty paths (the debt ledger sits under `.l9/`, which git ignores). The l9-ci-sdk clone is unmodified. `session_debt.py check` exits 0. I have no unpushed work and no PR.

CTO-STATUS: T-PROBE-REPEAT done MATCH
CTO-STATUS: stood-down (no unpushed work; the 2 end-session briefs were not delivered because the handoff tool requires a PR this read-only lane does not have)
