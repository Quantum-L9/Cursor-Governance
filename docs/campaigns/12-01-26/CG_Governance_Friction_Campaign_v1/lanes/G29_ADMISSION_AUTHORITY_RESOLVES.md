# Lane G29: An admission `authority_ref` must resolve to a recorded, accepted owner admission

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G29` (ADMISSION_AUTHORITY_RESOLVES), priority P1-HIGH.
- Spec authored by the independent auditor (lane-g) with the failing tests first; the builder (lane-a)
  copies the tests verbatim and writes the fix. The auditor does not write the fix.
- Base: `main` @ `0bcad36fd1fc4de3ec83a58a04c130b307b9694c`. Write: `Quantum-L9/Cursor-Governance` only, the paths under BUILDER WRITE PATHS.
- Read-only: `Quantum-L9/.github` (the ADRs are read, never changed).
- Operator decision: the master chose option (c), a pinned, shrink-only grandfather list (CTO ANSWER G29,
  2026-12-01). Option (b) is not built and R4's "bound for" phrase is not changed.

## DEFECT

`resolve_admission` in `skills/l9-coding-agent/scripts/verify_canonical_binding.py` (`_DECISION_FIELDS` at
`:1373`, the record check at `:1424-1429`, the per-subject loop at `:1440-1488`) returns
`ADMITTED_AND_CURRENT` for any record with a non-empty `authority_ref` and `decision: admit`. G28 measured a
placeholder text resolving as admitted. The fixture in the architect test module itself uses
`authority_ref: "fixture owner decision"` and admits.

## RULE (mechanical; derived from `Quantum-L9/.github` `docs/adr/ADR-033-domain-projection-architecture-v1.md:3`)

For every decision record, after the existing checks pass and before the subject is appended as admitted:

- **R1.** `authority_ref` names exactly one `Quantum-L9/.github ADR-<NNN>` (three digits). Otherwise refuse
  `NOT_ADMITTED` / `ADMISSION_AUTHORITY_UNRESOLVED`.
- **R2.** At the record's `admitted_revision` in the authority root, exactly one `docs/adr/ADR-<NNN>-*.md`
  exists. Otherwise refuse `NOT_ADMITTED` / `ADMISSION_AUTHORITY_RECORD_ABSENT`.
- **R3.** That ADR's `**Status:**` line begins with `Accepted` and contains `admitted`. Otherwise refuse
  `NOT_ADMITTED` / `ADMISSION_AUTHORITY_NOT_ACCEPTED` (ADR-043 at Candidate refuses).
- **R4.** Every governed session id (`session_[0-9A-Za-z]+`) in the part of `authority_ref` before the phrase
  `bound for` appears in that Status line. Otherwise refuse `NOT_ADMITTED` / `ADMISSION_AUTHORITY_MISMATCH`.
  Sessions after `bound for` cite a later binding instruction and are exempt.

The refusal carries `subject` (the candidate_ref) like the existing refusals.

## GRANDFATHER LIST (option c)

R1–R4 apply in full to every record except the eight below. They go into `verify_canonical_binding.py`
as a module-level tuple `_GRANDFATHERED_ADMISSIONS` of mappings with the keys `candidate_ref`,
`candidate_digest`, `binding` (repository path of the binding that holds the record) and `reason` (one line:
which rule it fails and why). A record is exempt only when its `candidate_ref` AND `candidate_digest` both
equal one entry; a changed digest is a new candidate and gets the full rule. The list is shrink-only: an
entry may be removed (when its owner records an accepted ADR admission), never added or changed. The test
`test_g29_grandfather_list_is_shrink_only` freezes the set at `0bcad36f`.

| candidate_ref | candidate_digest | binding | reason |
|---|---|---|---|
| `l9.projection/coding-agent-execution@1` | `sha256:27941a4987ec3861f4e312d991d8016e0769dafa5a5ed6026947c8dfdccc6346` | `governance/authority-bindings/coding-agent-execution.yaml` | R1: cites Quantum-L9/.github#179 (merge 69134217), no ADR; ADR-020 does not exist at 69134217 |
| `l9.projection/cursor-governance-operating-plane@2` | `sha256:eeb6ccea032035aaf48436abf8e76b6adeeac2f4c281dba9fbf549ab4aa387c8` | `governance/authority-bindings/operating-plane-v2.yaml` | R1: cites #196 and ADR-023 not as `Quantum-L9/.github ADR-NNN`; R3: ADR-023 is Candidate at 3dcdeaae |
| `l9.projection/architecture-intelligence@1` | `sha256:f4dfd0599742efb66de16d545a2c903a32fd3318d307c419ef51e89933fafec4` | `skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml` | R1: owner's verbatim chat instruction, no ADR; R3: ADR-019 at 7252e3b4 is Accepted but 'does not admit itself' |
| `l9.compose/architecture-intelligence@1` | `sha256:7b40fe358e3f1496a19389742874de622040fe124cb5139b8343680108df09c1` | `skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml` | same as its projection profile |
| `l9.projection/pr-audit@1` | `sha256:f38e47275f08cfe0d14af80d470a7e90af645d9e4612860062c16cbc57812941` | `skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml` | R1: owner's chat instruction naming two ADRs (021, 022); R3: both Candidate at bd3a0ccd |
| `l9.compose/pr-audit@1` | `sha256:b5807ebc8cc2d4ddd918a42f527738fe16aff4eda9cfb1d46998a2a50297bb90` | `skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml` | same as its projection profile |
| `l9.projection/strategic-planning-context@2` | `sha256:2940f0e2ae41676d262365c594b901f4e1de27be5249affbae9480f48633e173` | `governance/projection-bindings/strategic-planning-context.yaml` | R4: the binding session follows 'bound read-only into planner mode', not 'bound for', so it is read as an admission session absent from ADR-032's status line |
| `l9.compose/strategic-planning-context@2` | `sha256:933c3c33724ddeacd97bd7abe1c2a5444b4635a4656cd91c0901cf6cf430cf43` | `governance/projection-bindings/strategic-planning-context.yaml` | same as its projection profile |

Suggested literal (the builder may format it, the content is fixed):

```python
_GRANDFATHERED_ADMISSIONS: tuple[dict[str, str], ...] = (
    {"candidate_ref": "l9.projection/coding-agent-execution@1",
     "candidate_digest": "sha256:27941a4987ec3861f4e312d991d8016e0769dafa5a5ed6026947c8dfdccc6346",
     "binding": "governance/authority-bindings/coding-agent-execution.yaml",
     "reason": "R1: cites Quantum-L9/.github#179 (merge 69134217), no ADR; ADR-020 does not exist at 69134217"},
    {"candidate_ref": "l9.projection/cursor-governance-operating-plane@2",
     "candidate_digest": "sha256:eeb6ccea032035aaf48436abf8e76b6adeeac2f4c281dba9fbf549ab4aa387c8",
     "binding": "governance/authority-bindings/operating-plane-v2.yaml",
     "reason": "R1: cites #196 and ADR-023 not as `Quantum-L9/.github ADR-NNN`; R3: ADR-023 is Candidate at 3dcdeaae"},
    {"candidate_ref": "l9.projection/architecture-intelligence@1",
     "candidate_digest": "sha256:f4dfd0599742efb66de16d545a2c903a32fd3318d307c419ef51e89933fafec4",
     "binding": "skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml",
     "reason": "R1: owner's verbatim chat instruction, no ADR; R3: ADR-019 at 7252e3b4 is Accepted but 'does not admit itself'"},
    {"candidate_ref": "l9.compose/architecture-intelligence@1",
     "candidate_digest": "sha256:7b40fe358e3f1496a19389742874de622040fe124cb5139b8343680108df09c1",
     "binding": "skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml",
     "reason": "same as its projection profile"},
    {"candidate_ref": "l9.projection/pr-audit@1",
     "candidate_digest": "sha256:f38e47275f08cfe0d14af80d470a7e90af645d9e4612860062c16cbc57812941",
     "binding": "skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml",
     "reason": "R1: owner's chat instruction naming two ADRs (021, 022); R3: both Candidate at bd3a0ccd"},
    {"candidate_ref": "l9.compose/pr-audit@1",
     "candidate_digest": "sha256:b5807ebc8cc2d4ddd918a42f527738fe16aff4eda9cfb1d46998a2a50297bb90",
     "binding": "skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml",
     "reason": "same as its projection profile"},
    {"candidate_ref": "l9.projection/strategic-planning-context@2",
     "candidate_digest": "sha256:2940f0e2ae41676d262365c594b901f4e1de27be5249affbae9480f48633e173",
     "binding": "governance/projection-bindings/strategic-planning-context.yaml",
     "reason": "R4: the binding session follows 'bound read-only into planner mode', not 'bound for', so it is read as an admission session absent from ADR-032's status line"},
    {"candidate_ref": "l9.compose/strategic-planning-context@2",
     "candidate_digest": "sha256:933c3c33724ddeacd97bd7abe1c2a5444b4635a4656cd91c0901cf6cf430cf43",
     "binding": "governance/projection-bindings/strategic-planning-context.yaml",
     "reason": "same as its projection profile"},
)
```

All other committed records (the 18 ADR-033 and ADR-036 records in `governance/projection-bindings/`,
including `contracts-conformance@1` at `dcd9d009`) satisfy R1–R4 against the authority checkout at
`d0d2927`; they must not be grandfathered (`test_g29_adr_033_records_are_not_grandfathered`).

## TESTS (verbatim; apply this diff to `tests/skills/l9_global_architect/test_architecture_intelligence_binding.py`)

The diff (a) adds the rule constants, the frozen grandfather set and a loader for the core module above the
`Authority` fixture; (b) seeds ADR-033 (Accepted, admitted) and ADR-043 (Candidate) in the fixture
authority's first commit; (c) changes `_decide`'s default `authority_ref` from the placeholder to the
ADR-033-shaped ref; (d) appends nine tests.

```diff
diff --git a/tests/skills/l9_global_architect/test_architecture_intelligence_binding.py b/tests/skills/l9_global_architect/test_architecture_intelligence_binding.py
index 5aa9f5fb..0340ad0f 100644
--- a/tests/skills/l9_global_architect/test_architecture_intelligence_binding.py
+++ b/tests/skills/l9_global_architect/test_architecture_intelligence_binding.py
@@ -557,6 +557,96 @@ def test_producer_check_detects_drift(tmp_path: Path) -> None:
 # --- Authority separation (audit F1) and source-set closure (audit F3) -----------------------
 
 
+# --- G29: an authority_ref must resolve to a recorded, accepted owner admission ---------------
+# Rule (Quantum-L9/.github docs/adr/ADR-033-domain-projection-architecture-v1.md:3):
+#  R1 authority_ref names exactly one `Quantum-L9/.github ADR-<NNN>`
+#     else ADMISSION_AUTHORITY_UNRESOLVED
+#  R2 exactly one docs/adr/ADR-<NNN>-*.md exists at admitted_revision
+#     else ADMISSION_AUTHORITY_RECORD_ABSENT
+#  R3 its `**Status:**` line starts with Accepted and contains "admitted"
+#     else ADMISSION_AUTHORITY_NOT_ACCEPTED
+#  R4 every session id cited as the admission session (text before "bound for") appears in
+#     that Status line, else ADMISSION_AUTHORITY_MISMATCH
+# Every refusal is status NOT_ADMITTED. Exactly the records in _GRANDFATHERED_ADMISSIONS
+# (verify_canonical_binding.py, shrink-only) are exempt, matched on candidate_ref AND digest.
+
+CORE = REPO / "skills/l9-coding-agent/scripts/verify_canonical_binding.py"
+ADMISSION_SESSION = "session_017xwbxxt7rGKHw3NhwSXSP4"
+BINDING_SESSION = "session_017xwbxw3RduoWFP29VkobHR"
+ADR_033_STATUS = (
+    "**Status:** Accepted for semantic-foundation v3.36.0. The repository owner admitted "
+    "v3.36.0 on 2026-11-11 by an explicit instruction in a governed Claude Code session "
+    f"(`{ADMISSION_SESSION}`)."
+)
+ADR_043_STATUS = (
+    "**Status:** Candidate for semantic-foundation v3.46.0. Drafted on 2026-12-01; admission of "
+    "v3.46.0 is the acceptance gate; this record does not admit itself."
+)
+ADR_033_REF = (
+    "Quantum-L9/.github ADR-033, admitted by the repository owner on 2026-11-11 in governed "
+    f"session {ADMISSION_SESSION} (Quantum-L9/.github#239, Semantic Foundation v3.36.0); bound "
+    "for architect mode by the owner's instruction of 2026-11-12 in governed session "
+    f"{BINDING_SESSION}."
+)
+#: The eight live records exempted at 0bcad36. Shrink-only: an entry may be removed, never added
+#: or changed (candidate_ref, candidate_digest, binding file).
+FROZEN_GRANDFATHERED = {
+    (
+        "l9.projection/coding-agent-execution@1",
+        "sha256:27941a4987ec3861f4e312d991d8016e0769dafa5a5ed6026947c8dfdccc6346",
+        "governance/authority-bindings/coding-agent-execution.yaml",
+    ),
+    (
+        "l9.projection/cursor-governance-operating-plane@2",
+        "sha256:eeb6ccea032035aaf48436abf8e76b6adeeac2f4c281dba9fbf549ab4aa387c8",
+        "governance/authority-bindings/operating-plane-v2.yaml",
+    ),
+    (
+        "l9.projection/architecture-intelligence@1",
+        "sha256:f4dfd0599742efb66de16d545a2c903a32fd3318d307c419ef51e89933fafec4",
+        "skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml",
+    ),
+    (
+        "l9.compose/architecture-intelligence@1",
+        "sha256:7b40fe358e3f1496a19389742874de622040fe124cb5139b8343680108df09c1",
+        "skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml",
+    ),
+    (
+        "l9.projection/pr-audit@1",
+        "sha256:f38e47275f08cfe0d14af80d470a7e90af645d9e4612860062c16cbc57812941",
+        "skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml",
+    ),
+    (
+        "l9.compose/pr-audit@1",
+        "sha256:b5807ebc8cc2d4ddd918a42f527738fe16aff4eda9cfb1d46998a2a50297bb90",
+        "skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml",
+    ),
+    (
+        "l9.projection/strategic-planning-context@2",
+        "sha256:2940f0e2ae41676d262365c594b901f4e1de27be5249affbae9480f48633e173",
+        "governance/projection-bindings/strategic-planning-context.yaml",
+    ),
+    (
+        "l9.compose/strategic-planning-context@2",
+        "sha256:933c3c33724ddeacd97bd7abe1c2a5444b4635a4656cd91c0901cf6cf430cf43",
+        "governance/projection-bindings/strategic-planning-context.yaml",
+    ),
+}
+
+
+def _core():
+    spec = importlib.util.spec_from_file_location("verify_canonical_binding_g29", CORE)
+    assert spec and spec.loader
+    module = importlib.util.module_from_spec(spec)
+    previous = sys.dont_write_bytecode
+    sys.dont_write_bytecode = True
+    try:
+        spec.loader.exec_module(module)
+    finally:
+        sys.dont_write_bytecode = previous
+    return module
+
+
 class Authority:
     """A real git authority with canonical_sources, one source per class, and both profiles."""
 
@@ -568,6 +658,14 @@ class Authority:
         (root / "semantics").mkdir(parents=True)
         _git(root, "init", "-q", "-b", "trunk")
         self.write_sources(classes)
+        adr = root / "docs/adr"
+        adr.mkdir(parents=True)
+        (adr / "ADR-033-domain-projection-architecture-v1.md").write_text(
+            f"# ADR-033 — Domain Projection Architecture v1\n\n{ADR_033_STATUS}\n\n## Subject\n"
+        )
+        (adr / "ADR-043-independent-audit-and-auditor-execution-projection.md").write_text(
+            f"# ADR-043 — Independent audit\n\n{ADR_043_STATUS}\n\n## Subject\n"
+        )
         self.commit("canonical authority")
         _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
 
@@ -696,7 +794,7 @@ def _decide(binding: dict, revision: str, **override: object) -> None:
             "candidate_digest": pins[f"{kind}_profile_digest"],
             "decision": "admit",
             "admitted_revision": revision,
-            "authority_ref": "fixture owner decision",
+            "authority_ref": ADR_033_REF,
             **override,
         }
         for kind in ("projection", "composition")
@@ -1064,3 +1162,110 @@ def test_generation_holds_no_repository_publication_authority() -> None:
     assert (REPO / "ops/autonomy/surface_profile.yaml").is_file()
     for restated in ("make pr", "PR_REMEDIATE", "git push", "l9-pr-remediation"):
         assert restated not in publication, restated
+
+
+def _admission_with(authority: Authority, authority_ref: str) -> dict:
+    module = _module()
+    head = _git(authority.root, "rev-parse", "HEAD")
+    lock, binding = authority.lock_and_binding(head)
+    _decide(binding, head, authority_ref=authority_ref)
+    return module.resolve_admission(authority.root, head, head, lock, binding)
+
+
+def test_g29_placeholder_authority_ref_is_refused(authority: Authority) -> None:
+    admission = _admission_with(authority, "fixture owner decision")
+    assert (admission["status"], admission["reason"]) == (
+        "NOT_ADMITTED",
+        "ADMISSION_AUTHORITY_UNRESOLVED",
+    )
+
+
+def test_g29_authority_ref_naming_two_adrs_is_refused(authority: Authority) -> None:
+    ref = ADR_033_REF.replace("ADR-033,", "ADR-033 and Quantum-L9/.github ADR-043,")
+    admission = _admission_with(authority, ref)
+    assert (admission["status"], admission["reason"]) == (
+        "NOT_ADMITTED",
+        "ADMISSION_AUTHORITY_UNRESOLVED",
+    )
+
+
+def test_g29_adr_absent_at_the_admitted_revision_is_refused(authority: Authority) -> None:
+    admission = _admission_with(authority, ADR_033_REF.replace("ADR-033", "ADR-099"))
+    assert (admission["status"], admission["reason"]) == (
+        "NOT_ADMITTED",
+        "ADMISSION_AUTHORITY_RECORD_ABSENT",
+    )
+
+
+def test_g29_candidate_adr_is_refused(authority: Authority) -> None:
+    admission = _admission_with(authority, ADR_033_REF.replace("ADR-033", "ADR-043"))
+    assert (admission["status"], admission["reason"]) == (
+        "NOT_ADMITTED",
+        "ADMISSION_AUTHORITY_NOT_ACCEPTED",
+    )
+
+
+def test_g29_admission_session_not_in_the_adr_is_refused(authority: Authority) -> None:
+    ref = ADR_033_REF.replace(ADMISSION_SESSION, "session_017xwbxNOTTHEADMITTER0")
+    admission = _admission_with(authority, ref)
+    assert (admission["status"], admission["reason"]) == (
+        "NOT_ADMITTED",
+        "ADMISSION_AUTHORITY_MISMATCH",
+    )
+
+
+def test_g29_adr_033_shaped_record_is_admitted(authority: Authority) -> None:
+    # The binding-instruction session after "bound for" is exempt from R4.
+    admission = _admission_with(authority, ADR_033_REF)
+    assert (admission["status"], admission["reason"]) == ("ADMITTED_AND_CURRENT", "ADMITTED")
+    assert {d["authority_ref"] for d in admission["decisions"]} == {ADR_033_REF}
+
+
+def test_g29_grandfathered_ref_with_another_digest_gets_the_full_rule(
+    authority: Authority,
+) -> None:
+    # The fixture candidates carry grandfathered refs, but not their frozen digests: a changed
+    # digest is a new candidate, so the placeholder authority_ref is refused.
+    frozen = {(ref, digest) for ref, digest, _ in FROZEN_GRANDFATHERED}
+    head = _git(authority.root, "rev-parse", "HEAD")
+    _, binding = authority.lock_and_binding(head)
+    pins = binding["input"]["authority"]
+    for kind in ("projection", "composition"):
+        ref = pins[f"{kind}_profile_ref"]
+        assert ref in {r for r, _ in frozen}
+        assert (ref, pins[f"{kind}_profile_digest"]) not in frozen
+    admission = _admission_with(authority, "fixture owner decision")
+    assert (admission["status"], admission["reason"]) == (
+        "NOT_ADMITTED",
+        "ADMISSION_AUTHORITY_UNRESOLVED",
+    )
+
+
+def test_g29_grandfather_list_is_shrink_only() -> None:
+    entries = _core()._GRANDFATHERED_ADMISSIONS
+    live = {(e["candidate_ref"], e["candidate_digest"], e["binding"]) for e in entries}
+    assert len(live) == len(entries), "duplicate grandfather entry"
+    added = sorted(live - FROZEN_GRANDFATHERED)
+    assert not added, f"added or changed: {added}"
+    for entry in entries:
+        assert isinstance(entry["reason"], str) and entry["reason"].strip()
+
+
+def test_g29_live_grandfathered_records_are_exactly_the_committed_decisions() -> None:
+    # Regression guard: each live grandfather entry matches the committed decision record by
+    # exact ref and digest in the binding it names, so those modes stay ADMITTED_AND_CURRENT.
+    for entry in _core()._GRANDFATHERED_ADMISSIONS:
+        document = yaml.safe_load((REPO / entry["binding"]).read_text())
+        decisions = document["admission"]["decisions"]
+        matched = [d for d in decisions if d["candidate_ref"] == entry["candidate_ref"]]
+        assert len(matched) == 1, entry["candidate_ref"]
+        assert matched[0]["candidate_digest"] == entry["candidate_digest"], entry["candidate_ref"]
+
+
+def test_g29_adr_033_records_are_not_grandfathered() -> None:
+    # The ADR-033 records satisfy R1-R4 on their own; exempting them would hide a regression.
+    binding = REPO / "governance/projection-bindings/contracts-conformance.yaml"
+    decisions = yaml.safe_load(binding.read_text())["admission"]["decisions"]
+    refs = {d["candidate_ref"] for d in decisions}
+    grandfathered = {e["candidate_ref"] for e in _core()._GRANDFATHERED_ADMISSIONS}
+    assert refs and not refs & grandfathered
```

## RED OUTPUT on `0bcad36fd1fc4de3ec83a58a04c130b307b9694c` (the module as above, the code unchanged)

Command: `.venv/bin/python -m pytest tests/skills/l9_global_architect/test_architecture_intelligence_binding.py -q`

```
FAILED test_g29_placeholder_authority_ref_is_refused
FAILED test_g29_authority_ref_naming_two_adrs_is_refused
FAILED test_g29_adr_absent_at_the_admitted_revision_is_refused
FAILED test_g29_candidate_adr_is_refused
FAILED test_g29_admission_session_not_in_the_adr_is_refused
FAILED test_g29_grandfathered_ref_with_another_digest_gets_the_full_rule
FAILED test_g29_grandfather_list_is_shrink_only
FAILED test_g29_live_grandfathered_records_are_exactly_the_committed_decisions
FAILED test_g29_adr_033_records_are_not_grandfathered
9 failed, 47 passed in 14.98s
```

The 47 existing tests stay green with the new fixture (ADR-shaped default), so the change to `_decide` is
not a weakening. The five R1–R4 refusal tests and the grandfather-digest test fail because the code admits
them; the three grandfather-list tests fail with `AttributeError: … has no attribute
'_GRANDFATHERED_ADMISSIONS'`.

## COMPANION FIXTURE CHANGE (required, same PR)

`tests/skills/l9_pr_audit/test_canonical_authority_binding.py` uses the same placeholder
(`authority_ref: "fixture owner decision"`, `:693`) with fixture digests for the `pr-audit@1` refs, which are
not the frozen digests, so after the fix its admitted-path tests would refuse. Apply the same three fixture
edits there: seed the two ADR files in `Authority.__init__` before `self.commit("canonical authority")`
(`:565`), and default `_decide` (`:684`) to the ADR-033-shaped ref (import or repeat the constants). No
assertion in that module changes.

## BUILDER WRITE PATHS

- `skills/l9-coding-agent/scripts/verify_canonical_binding.py` (R1–R4 in `resolve_admission`, `_GRANDFATHERED_ADMISSIONS`)
- `tests/skills/l9_global_architect/test_architecture_intelligence_binding.py` (the diff above, verbatim)
- `tests/skills/l9_pr_audit/test_canonical_authority_binding.py` (fixture default only)

## DONE

- The nine G29 tests and every existing test in both modules pass; `make pr` green.
- Live modes stay admitted: the binding verifiers in admitted mode against the authority checkout
  (`coding_agent_mode.py on`, `architect_mode.py on`, `cto_mode.py on`, `planner_mode.py on`) still report
  ACTIVE / `ADMITTED_AND_CURRENT`; record the outputs in the PR.
- The auditor re-audits the builder's PR at its exact head.

## NON-GOALS

- No change to any binding file, ADR or `Quantum-L9/.github`. No new grandfather entry. No change to R4's
  phrase. Option (b) (PR-merge evidence) is not built.
