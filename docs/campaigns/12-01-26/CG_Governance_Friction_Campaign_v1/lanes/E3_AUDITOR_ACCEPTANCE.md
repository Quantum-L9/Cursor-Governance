# Lane E3: auditor acceptance (red test first)

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `E3`. Auditor: lane-h (AUDITOR-2); builder: lane-a. CTO
  directive 2026-12-01: "`ops/autonomy/cto_mode.py launch-spec` refuses a builder launch whose brief carries
  no auditor acceptance list. Auditor and docs-only briefs are exempt."
- Hard boundary (CTO): E3 does not touch `governance/cto-mode/MODE.yaml`, `commands/lcto.md`,
  `ops/autonomy/projection_mode.py`, `ops/autonomy/cto_integrate.py` or the integration-receipt schema; the
  memory campaign's CTO-VELOCITY lane builds on E3 afterwards.
- Red base: `main` @ `cd482a0129ba4106e54f7aaf39609fdb83bc07be`.
- The builder creates `tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py` **byte-for-byte** from the
  block below (sha256 `3402a43c09294d21bb9fec4d9bf9ccfd23ffc34da85a3517354edc6127fae453`) and never edits it.
  It lives in this document because a red test in the tree fails the `make pr` gate.

## Feasible inside the boundary

The launch-spec parser and handler live in `projection_mode.py` (`_parser`, `_print_launch_spec`), which E3 may
not edit. `cto_mode.py` (today a 57-line shim that binds `MODE = ProjectionMode("cto")`) can subclass
`ProjectionMode`, override `_parser` (add `--brief`) and `_print_launch_spec` (judge the brief, then delegate),
and bind `MODE` to the subclass. `projection_mode` is imported by the test read-only, for the stub-revision
value, as `test_cto_mode.py` already does. `build_launch_spec` (the library) is unchanged (A15).

## Brief contract the test encodes

| Rule | Cases |
|---|---|
| `--brief <path>`; a builder launch without one is refused `BRIEF_REQUIRED`; an unreadable path `BRIEF_UNREADABLE` | A1, A2 |
| `Brief-Kind: builder\|auditor\|docs` on its own line; absent is `builder` (fail closed); another value `BRIEF_KIND_UNKNOWN` | A6, A7 |
| builder: `## AUDITOR ACCEPTANCE` with at least one non-placeholder item (not empty, `TBD`, `TODO`, `none`, `n/a`, `-`), else `BRIEF_AUDITOR_ACCEPTANCE_MISSING` | A3, A4 |
| builder: `## PUBLISH` naming `PR_REMEDIATE=0 make pr` or `PR_REMEDIATE=0 l9 pr` (a raw push or a remediating `make pr` does not count), else `BRIEF_PUBLISH_STEP_MISSING` | A5, A8 |
| auditor exempt; docs exempt while every `## WRITE PATHS` item is under `docs/` or ends `.md`, else `BRIEF_DOCS_KIND_WRITES_CODE` | A9, A10, A11 |
| `--role cto` needs no brief | A12 |
| refusal: exit 4, `{"mode": "REFUSED", "reason": <code>}`, no `create_session`; judged before the stub preflight; `--allow-stub-drift` never overrides it and nothing is logged | A13, A14 |
| admitted: spec gains `"brief": {"path", "sha256", "kind"}`; every other key equals `build_launch_spec`'s; no `.l9` written | A8 |
| the library builder takes no brief | A15 |

## Open for the CTO (not encoded)

1. **Existing CLI tests.** `tests/ops/autonomy/test_cto_mode.py` launches a coding agent with no brief in
   `test_launch_spec_cli_prints_json`, `test_launch_preflight_match_proceeds[launch-spec]` and
   `test_launch_preflight_operator_override_is_logged[launch-spec]`; under E3 they are refused. Recommended:
   add that file to E3's write paths, only to pass a valid builder brief to those three, with no assertion
   removed.
2. **Documented command.** `commands/lcto.md:96` (out of bounds) shows the launch without `--brief`, so it is
   refused after E3 until CTO-VELOCITY updates it, with `MODE.yaml:283-284,315`.
3. **Publish step.** Your first item-4 text required an in-brief publish step; the E3 directive names only
   the acceptance list. Encoded (A5); drop A5 and the publish rows if you rule otherwise.

Existing suites on `cd482a01`: `test_cto_mode.py` and `test_cto_reports_to_master.py` give 163 passed.

## Red output on `cd482a0129ba4106e54f7aaf39609fdb83bc07be`

`.venv/bin/python -m pytest -q tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py` (A12 and A15 already
hold and stay green):

```text
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a1_builder_launch_without_brief_is_refused
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a2_unreadable_brief_is_refused
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a3_builder_brief_without_acceptance_is_refused
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a4_placeholder_acceptance_is_refused[]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a4_placeholder_acceptance_is_refused[- TBD]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a4_placeholder_acceptance_is_refused[- TODO]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a4_placeholder_acceptance_is_refused[- none]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a4_placeholder_acceptance_is_refused[- n/a]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a4_placeholder_acceptance_is_refused[-]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a5_builder_brief_without_the_publish_step_is_refused[no-section]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a5_builder_brief_without_the_publish_step_is_refused[raw-push]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a5_builder_brief_without_the_publish_step_is_refused[remediating-make-pr]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a6_a_brief_with_no_kind_line_is_a_builder
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a7_unknown_brief_kind_is_refused
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a8_complete_builder_brief_is_admitted_and_bound[make-pr]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a8_complete_builder_brief_is_admitted_and_bound[l9-pr]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a8_admitted_launch_is_otherwise_unchanged
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a9_auditor_brief_is_exempt
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a10_docs_brief_is_exempt
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a11_docs_brief_that_writes_code_is_refused[one-code-path]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a11_docs_brief_that_writes_code_is_refused[a-test-path]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a11_docs_brief_that_writes_code_is_refused[no-write-paths]
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a13_brief_refusal_is_not_overridden_by_stub_drift_override
FAILED tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py::test_a14_brief_check_precedes_stub_preflight
24 failed, 2 passed in 3.73s
```

## TEST (verbatim: create `tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py`)

````python
"""E3 acceptance: ``cto_mode.py launch-spec`` refuses a builder launch with no auditor acceptance.

Auditor-first (lane-h, CG-GOV-FRICTION-2026-12-01-v1). The builder (lane-a) never edits this file.
The change lives in ``ops/autonomy/cto_mode.py`` only: governance/cto-mode/MODE.yaml,
commands/lcto.md, ops/autonomy/projection_mode.py and ops/autonomy/cto_integrate.py are not
edited (CTO hard boundary). ``projection_mode`` is imported here read-only, for the stub-revision
preflight value, exactly as ``test_cto_mode.py`` does.

Brief contract (the CTO-STATUS E3-ACCEPTANCE list of 2026-12-01):
- ``launch-spec --brief <path>``: a UTF-8 Markdown brief.
- ``Brief-Kind: builder|auditor|docs`` on its own line; absent means ``builder`` (fail closed).
- builder: a ``## AUDITOR ACCEPTANCE`` section with at least one non-placeholder list item, and a
  ``## PUBLISH`` section naming ``PR_REMEDIATE=0 make pr`` or ``PR_REMEDIATE=0 l9 pr``.
- auditor: exempt. docs: exempt, but every ``## WRITE PATHS`` item is under ``docs/`` or ends
  ``.md``.
- ``--role cto`` needs no brief.
- A refusal exits 4 with ``{"mode": "REFUSED", "reason": <code>}`` on stdout, is decided before
  the stub-revision preflight, and ``--allow-stub-drift`` never overrides it.
- An accepted spec carries ``"brief": {"path", "sha256", "kind"}``.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
CTO_MODE = REPO / "ops" / "autonomy" / "cto_mode.py"
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import projection_mode  # noqa: E402  (read-only: the expected stub revision)

REFUSED_EXIT = 4
MODEL = "child-model-x"

BUILDER = """# Lane X: an example builder lane
Brief-Kind: builder

## WRITE PATHS
- ops/autonomy/example.py

## AUDITOR ACCEPTANCE
- tests/ops/autonomy/test_example.py::test_refuses is red before the change and green after

## PUBLISH
Finish with `PR_REMEDIATE=0 make pr`, then write CTO-STATUS: ready-to-merge.
"""


def _stub_env(revision: str | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["L9_STUB_REVISION"] = (
        revision
        or projection_mode.launch_preflight({}, Path("/nonexistent"))["stub_revision_expected"]
    )
    for name in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID", "L9_SESSION_ID"):
        env.pop(name, None)
    return env


def _brief(tmp_path: Path, text: str, name: str = "BRIEF.md") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def _launch(
    tmp_path: Path,
    *extra: str,
    brief: Path | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    workspace = tmp_path / "ws"
    workspace.mkdir(exist_ok=True)
    argv = [
        sys.executable,
        str(CTO_MODE),
        "launch-spec",
        "--cto-session",
        "session_cto_e3",
        "--lane-repo",
        "acme/lane",
        "--model",
        MODEL,
        "--workspace",
        str(workspace),
    ]
    if brief is not None:
        argv += ["--brief", str(brief)]
    return subprocess.run(
        [*argv, *extra],
        capture_output=True,
        text=True,
        env=env or _stub_env(),
        timeout=120,
    )


def _refused(result: subprocess.CompletedProcess[str], reason: str) -> None:
    assert result.returncode == REFUSED_EXIT, (result.returncode, result.stdout, result.stderr)
    verdict = json.loads(result.stdout)
    assert verdict["mode"] == "REFUSED", verdict
    assert verdict["reason"] == reason, verdict
    assert "create_session" not in result.stdout


# --- A1-A7: refusals ---------------------------------------------------------------


def test_a1_builder_launch_without_brief_is_refused(tmp_path: Path) -> None:
    _refused(_launch(tmp_path), "BRIEF_REQUIRED")


def test_a2_unreadable_brief_is_refused(tmp_path: Path) -> None:
    _refused(_launch(tmp_path, brief=tmp_path / "missing.md"), "BRIEF_UNREADABLE")


def test_a3_builder_brief_without_acceptance_is_refused(tmp_path: Path) -> None:
    text = BUILDER.replace(
        "## AUDITOR ACCEPTANCE\n"
        "- tests/ops/autonomy/test_example.py::test_refuses is red before the change and green "
        "after\n\n",
        "",
    )
    assert "AUDITOR ACCEPTANCE" not in text
    _refused(_launch(tmp_path, brief=_brief(tmp_path, text)), "BRIEF_AUDITOR_ACCEPTANCE_MISSING")


@pytest.mark.parametrize("item", ["", "- TBD", "- TODO", "- none", "- n/a", "-"])
def test_a4_placeholder_acceptance_is_refused(tmp_path: Path, item: str) -> None:
    text = BUILDER.replace(
        "- tests/ops/autonomy/test_example.py::test_refuses is red before the change and green "
        "after",
        item,
    )
    _refused(_launch(tmp_path, brief=_brief(tmp_path, text)), "BRIEF_AUDITOR_ACCEPTANCE_MISSING")


@pytest.mark.parametrize(
    "publish",
    [
        None,
        "## PUBLISH\nPush with `git push origin HEAD` and open the PR by hand.\n",
        "## PUBLISH\nRun `make pr` when done.\n",
    ],
    ids=["no-section", "raw-push", "remediating-make-pr"],
)
def test_a5_builder_brief_without_the_publish_step_is_refused(
    tmp_path: Path, publish: str | None
) -> None:
    head, _, _ = BUILDER.partition("## PUBLISH")
    text = head + (publish or "")
    _refused(_launch(tmp_path, brief=_brief(tmp_path, text)), "BRIEF_PUBLISH_STEP_MISSING")


def test_a6_a_brief_with_no_kind_line_is_a_builder(tmp_path: Path) -> None:
    text = "# Lane X\n\n## WRITE PATHS\n- ops/autonomy/example.py\n"
    _refused(_launch(tmp_path, brief=_brief(tmp_path, text)), "BRIEF_AUDITOR_ACCEPTANCE_MISSING")


def test_a7_unknown_brief_kind_is_refused(tmp_path: Path) -> None:
    text = BUILDER.replace("Brief-Kind: builder", "Brief-Kind: reviewer")
    _refused(_launch(tmp_path, brief=_brief(tmp_path, text)), "BRIEF_KIND_UNKNOWN")


# --- A8-A12: what is admitted ------------------------------------------------------------


def _spec(result: subprocess.CompletedProcess[str]) -> dict:
    assert result.returncode == 0, (result.stdout, result.stderr)
    return json.loads(result.stdout)


@pytest.mark.parametrize(
    "publish", ["PR_REMEDIATE=0 make pr", "PR_REMEDIATE=0 l9 pr"], ids=["make-pr", "l9-pr"]
)
def test_a8_complete_builder_brief_is_admitted_and_bound(tmp_path: Path, publish: str) -> None:
    text = BUILDER.replace("PR_REMEDIATE=0 make pr", publish)
    brief = _brief(tmp_path, text)
    spec = _spec(_launch(tmp_path, brief=brief))
    assert spec["brief"] == {
        "path": str(brief),
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "kind": "builder",
    }
    assert spec["create_session"]["model"] == MODEL
    assert spec["add_repo"] == [{"owner": "acme", "repo": "lane", "access": "push"}]
    assert spec["preflight"]["ok"] is True
    assert "cto:session_cto_e3" in spec["create_session"]["tags"]
    assert not (tmp_path / "ws" / ".l9").exists()


def test_a8_admitted_launch_is_otherwise_unchanged(tmp_path: Path) -> None:
    """The gate adds the brief record and nothing else to what launch-spec prints."""
    spec = _spec(_launch(tmp_path, brief=_brief(tmp_path, BUILDER)))
    expected = projection_mode.build_launch_spec(
        projection_mode.ProjectionMode("cto").load_contract(),
        "session_cto_e3",
        ["acme/lane"],
        model=MODEL,
    )
    assert set(spec) == {*expected, "preflight", "brief"}
    for key in expected:
        assert spec[key] == expected[key], key


def test_a9_auditor_brief_is_exempt(tmp_path: Path) -> None:
    text = "# Audit lane\nBrief-Kind: auditor\n\n## SCOPE\nAudit PR #1 at its head.\n"
    assert _spec(_launch(tmp_path, brief=_brief(tmp_path, text)))["brief"]["kind"] == "auditor"


def test_a10_docs_brief_is_exempt(tmp_path: Path) -> None:
    text = (
        "# Docs lane\nBrief-Kind: docs\n\n## WRITE PATHS\n- docs/campaigns/x/SPEC.md\n- README.md\n"
    )
    assert _spec(_launch(tmp_path, brief=_brief(tmp_path, text)))["brief"]["kind"] == "docs"


@pytest.mark.parametrize(
    "paths",
    ["- docs/campaigns/x/SPEC.md\n- ops/autonomy/x.py\n", "- tests/ops/test_x.py\n", None],
    ids=["one-code-path", "a-test-path", "no-write-paths"],
)
def test_a11_docs_brief_that_writes_code_is_refused(tmp_path: Path, paths: str | None) -> None:
    text = "# Docs lane\nBrief-Kind: docs\n" + (f"\n## WRITE PATHS\n{paths}" if paths else "")
    _refused(_launch(tmp_path, brief=_brief(tmp_path, text)), "BRIEF_DOCS_KIND_WRITES_CODE")


def test_a12_cto_role_needs_no_brief(tmp_path: Path) -> None:
    spec = _spec(_launch(tmp_path, "--role", "cto"))
    assert spec["role"] == "cto"


# --- A13-A15: ordering, override and the library ----------------------------------------


def test_a13_brief_refusal_is_not_overridden_by_stub_drift_override(tmp_path: Path) -> None:
    result = _launch(
        tmp_path,
        "--allow-stub-drift",
        "operator says go",
        env=_stub_env("2000-01-01.1"),
    )
    _refused(result, "BRIEF_REQUIRED")
    assert not (tmp_path / "ws" / projection_mode.PREFLIGHT_OVERRIDE_LOG).exists()


def test_a14_brief_check_precedes_stub_preflight(tmp_path: Path) -> None:
    _refused(_launch(tmp_path, env=_stub_env("2000-01-01.1")), "BRIEF_REQUIRED")


def test_a15_the_library_builder_takes_no_brief() -> None:
    """Library callers (test_cto_reports_to_master, swarm_role_gate) are unaffected."""
    spec = projection_mode.build_launch_spec(
        projection_mode.ProjectionMode("cto").load_contract(),
        "session_cto_e3",
        ["acme/lane"],
        model=MODEL,
    )
    assert spec["role"] == projection_mode.ROLE_CODING_AGENT
    assert "brief" not in spec
````

## Revision 2 (2026-12-01): CTO approval and the `test_cto_mode.py` patch

CTO approval of this acceptance at `859b53ac`, as written: the subclass design in `cto_mode.py`, the brief
contract and A1-A15. Rulings:

1. `tests/ops/autonomy/test_cto_mode.py` joins E3's write paths, only for the patch below. The builder applies
   it verbatim, with no other change to that file.
2. `commands/lcto.md:96` and `MODE.yaml:283-284,315` go to CTO-VELOCITY (#1315). E3 merges after #1315 or
   together with it.
3. A5 and the publish rows stay: F-CROSS-SESSION-PUBLISH, every builder brief carries its publish step.

**Call sites.** E3 breaks six existing call sites:

- `test_launch_spec_cli_prints_json`
- `test_launch_preflight_match_proceeds[launch-spec]`
- `test_launch_preflight_operator_override_is_logged[launch-spec]`
- `test_launch_preflight_mismatch_is_refused[...-launch-spec]`, for each of the three revisions

The last three reach launch-spec through the shared `_cli` helper. They now get `BRIEF_REQUIRED` before the
stub preflight (A14), not the drift reason they assert. The patch therefore adds a builder-brief helper, gives
the direct call in `test_launch_spec_cli_prints_json` a brief, and gives `_cli` a brief for `launch-spec`. That
covers all six; no assertion is removed or weakened. `test_launch_preflight_blank_override_does_not_override`
still exits 4 either way.

**Builder constraint.** `test_launch_spec_cli_requires_session_and_lane` expects exit 2 for a missing session or
lane, so the brief is judged after argparse's usage errors and before the stub preflight.

**Evidence.**

- A throwaway prototype of the subclass design in `cto_mode.py` (written, run and reverted by the auditor; not
  committed) passes everything with the patch applied: the E3 acceptance gives 26 passed;
  `test_cto_mode.py` + `test_cto_reports_to_master.py` give 163 passed. Without the patch, the same prototype
  fails exactly the six call sites above (6 failed, 114 passed).
- The patch applies cleanly to `test_cto_mode.py` at `main` `2eea21b6` (file sha256 after applying
  `68f8c263bf6ed42ac200421fd84542c8622f4b9466f0b04f5cfcde1ba634e718`).
- **Overlap with #1315.** #1315 (head `6478de2b`) edits `test_cto_mode.py` only near base lines 554-560 and
  576-581. These three hunks sit at 844-930 and are disjoint: the patch applies to #1315's version of the file
  at offset +192 lines, and `git merge-tree` of this branch with #1315 reports no conflict. `make pr`'s
  merge-tree probe decides at publish.

Patch sha256 (as published; the repository's whitespace fixer turns the two single-space blank context lines into empty lines, which `git apply` accepts): `c418cb724e3c7ad7324a04734a02dbf9372357a6e1183f4a8c6b8f488596f6ba`. Apply it with `git apply` from the
repository root.

## PATCH (verbatim: apply to `tests/ops/autonomy/test_cto_mode.py`)

````diff
diff --git a/tests/ops/autonomy/test_cto_mode.py b/tests/ops/autonomy/test_cto_mode.py
index 3f06abb3..a4cc00e6 100644
--- a/tests/ops/autonomy/test_cto_mode.py
+++ b/tests/ops/autonomy/test_cto_mode.py
@@ -844,6 +844,24 @@ def test_launch_spec_without_declared_child_session_fails_closed() -> None:
         projection_mode.build_launch_spec(contract, "s", ["acme/lane"], model=MODEL)


+_BUILDER_BRIEF = """# Lane X
+Brief-Kind: builder
+
+## AUDITOR ACCEPTANCE
+- tests/ops/autonomy/test_x.py::test_y is red before the change and green after
+
+## PUBLISH
+Finish with `PR_REMEDIATE=0 make pr`.
+"""
+
+
+def _builder_brief(directory: Path) -> str:
+    """A complete builder brief: E3 refuses a coding-agent launch without one."""
+    path = directory / "BRIEF.md"
+    path.write_text(_BUILDER_BRIEF, encoding="utf-8")
+    return str(path)
+
+
 def test_launch_spec_cli_prints_json(tmp_path: Path) -> None:
     out = subprocess.run(
         [
@@ -860,6 +878,8 @@ def test_launch_spec_cli_prints_json(tmp_path: Path) -> None:
             "lane:x",
             "--workspace",
             str(tmp_path),
+            "--brief",
+            _builder_brief(tmp_path),
         ],
         capture_output=True,
         text=True,
@@ -907,7 +927,7 @@ def test_launch_spec_is_cto_only(module: str) -> None:
 def _cli(command: str, tmp_path: Path, env: dict[str, str], *extra: str):
     argv = [sys.executable, str(REPO / "ops/autonomy/cto_mode.py"), command, "--cto-session", "s"]
     if command == "launch-spec":
-        argv += ["--lane-repo", "acme/lane", "--model", MODEL]
+        argv += ["--lane-repo", "acme/lane", "--model", MODEL, "--brief", _builder_brief(tmp_path)]
     return subprocess.run(
         [*argv, "--workspace", str(tmp_path), *extra],
         capture_output=True,
````
