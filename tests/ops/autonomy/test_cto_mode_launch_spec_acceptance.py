"""E3 acceptance: ``cto_mode.py launch-spec`` refuses a builder launch whose brief carries no spec.

Auditor-first (lane-h, CG-GOV-FRICTION-2026-12-01-v1). The builder (lane-a) never edits this file.
The change lives in ``ops/autonomy/cto_mode.py`` only: governance/cto-mode/MODE.yaml,
commands/lcto.md, ops/autonomy/projection_mode.py and ops/autonomy/cto_integrate.py are not
edited (CTO hard boundary). ``projection_mode`` is imported here read-only, for the stub-revision
preflight value, exactly as ``test_cto_mode.py`` does.

Brief contract (the CTO-STATUS E3-ACCEPTANCE list of 2026-12-01, as amended 2026-12-02 by the
owner's decisions AUDIT-FLOW and SPEC-IN-PR, which retired the "auditor acceptance list": a
builder brief carries the CTO's spec path and acceptance criteria; who wrote them is not checked):
- ``launch-spec --brief <path>``: a UTF-8 Markdown brief.
- ``Brief-Kind: builder|auditor|docs`` on its own line; absent means ``builder`` (fail closed).
- builder: a ``## SPEC`` section that names the spec path (a ``.md`` path) and carries at least
  one non-placeholder list item (an acceptance criterion); otherwise refused
  ``BRIEF_SPEC_ACCEPTANCE_MISSING``. A ``## AUDITOR ACCEPTANCE`` section no longer satisfies it.
  And a ``## PUBLISH`` section naming ``PR_REMEDIATE=0 make pr`` or ``PR_REMEDIATE=0 l9 pr``.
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

## SPEC
docs/campaigns/x/lanes/X_EXAMPLE.md
- launch-spec refuses an incomplete brief with exit 4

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


_SPEC_SECTION = (
    "## SPEC\ndocs/campaigns/x/lanes/X_EXAMPLE.md\n"
    "- launch-spec refuses an incomplete brief with exit 4\n\n"
)


@pytest.mark.parametrize(
    "section",
    [
        "",
        "## SPEC\ndocs/campaigns/x/lanes/X_EXAMPLE.md\n\n",
        "## SPEC\n- launch-spec refuses an incomplete brief with exit 4\n\n",
        "## AUDITOR ACCEPTANCE\n- tests/ops/autonomy/test_example.py::test_refuses is red\n\n",
    ],
    ids=["no-spec", "path-without-criteria", "criteria-without-path", "retired-auditor-list"],
)
def test_a3_builder_brief_without_spec_acceptance_is_refused(tmp_path: Path, section: str) -> None:
    assert _SPEC_SECTION in BUILDER
    text = BUILDER.replace(_SPEC_SECTION, section)
    _refused(_launch(tmp_path, brief=_brief(tmp_path, text)), "BRIEF_SPEC_ACCEPTANCE_MISSING")


@pytest.mark.parametrize("item", ["", "- TBD", "- TODO", "- none", "- n/a", "-"])
def test_a4_placeholder_acceptance_is_refused(tmp_path: Path, item: str) -> None:
    text = BUILDER.replace("- launch-spec refuses an incomplete brief with exit 4", item)
    _refused(_launch(tmp_path, brief=_brief(tmp_path, text)), "BRIEF_SPEC_ACCEPTANCE_MISSING")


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
    _refused(_launch(tmp_path, brief=_brief(tmp_path, text)), "BRIEF_SPEC_ACCEPTANCE_MISSING")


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


# --- adversarial kind and path scope -------------------------------------------------------


@pytest.mark.parametrize(
    "brief",
    [
        "Brief-Kind: auditor\nBrief-Kind: builder\n## WRITE PATHS\n- ops/autonomy/example.py",
        "Brief-Kind: docs\n## WRITE PATHS\n- docs/../ops/autonomy/example.py",
    ],
)
def test_exemption_cannot_hide_contradictory_or_non_documentation_scope(brief: str) -> None:
    import cto_mode

    reason, _kind = cto_mode.judge_brief(brief)
    assert reason is not None


def test_contradictory_kind_refuses_the_launch(tmp_path: Path) -> None:
    text = "Brief-Kind: auditor\nBrief-Kind: builder\n## WRITE PATHS\n- ops/autonomy/example.py\n"
    _refused(_launch(tmp_path, brief=_brief(tmp_path, text)), "BRIEF_KIND_CONTRADICTORY")


def test_docs_path_escape_refuses_the_launch(tmp_path: Path) -> None:
    text = "Brief-Kind: docs\n## WRITE PATHS\n- docs/../ops/autonomy/example.py\n"
    result = _launch(tmp_path, brief=_brief(tmp_path, text))
    _refused(result, "BRIEF_DOCS_KIND_WRITES_CODE")
    assert "create_session" not in result.stdout


def test_valid_kinds_stay_accepted() -> None:
    import cto_mode

    auditor, auditor_kind = cto_mode.judge_brief("Brief-Kind: auditor\n")
    docs, docs_kind = cto_mode.judge_brief(
        "Brief-Kind: docs\n## WRITE PATHS\n- docs/campaigns/x/SPEC.md\n- README.md\n"
    )
    builder, builder_kind = cto_mode.judge_brief(BUILDER)
    assert auditor is None and auditor_kind == "auditor"
    assert docs is None and docs_kind == "docs"
    assert builder is None and builder_kind == "builder"


@pytest.mark.parametrize(
    "paths",
    ["+ ops/autonomy/x.py\n", "Also writes ops/autonomy/x.py.\n", "2) `ops/autonomy/x.py`\n"],
    ids=["plus-item", "prose-line", "paren-numbered-code-span"],
)
def test_docs_brief_sees_a_code_path_however_it_is_written(paths: str) -> None:
    import cto_mode

    text = "Brief-Kind: docs\n## WRITE PATHS\n- docs/campaigns/x/SPEC.md\n" + paths
    assert cto_mode.judge_brief(text) == ("BRIEF_DOCS_KIND_WRITES_CODE", "docs")


def test_docs_brief_prose_around_documentation_paths_stays_exempt() -> None:
    import cto_mode

    text = (
        "Brief-Kind: docs\n## WRITE PATHS\n"
        "- `docs/campaigns/x/SPEC.md` (the spec) and `README.md`\n"
        "### notes\n1. docs/campaigns/x/NOTES.md\n"
    )
    assert cto_mode.judge_brief(text) == (None, "docs")


@pytest.mark.parametrize(
    "body",
    [
        "## **Write paths**\n- Makefile\n",
        "## WRITE PATHS\n- docs/campaigns/x/SPEC.md the spec\n",
        "## WRITE PATHS\n- `docs/campaigns/x/SPEC.md`\n## WRITE PATHS:\n- `pyproject.toml`\n",
    ],
    ids=["bold-heading", "unquoted-prose-is-paths", "second-colon-section"],
)
def test_docs_brief_section_and_bare_words_fail_closed(body: str) -> None:
    import cto_mode

    assert cto_mode.judge_brief("Brief-Kind: docs\n" + body) == (
        "BRIEF_DOCS_KIND_WRITES_CODE",
        "docs",
    )


# --- AUDIT-FLOW / SPEC-IN-PR (2026-12-02): the builder brief names the CTO's lane spec ------

_SPEC_BRIEF = """# Lane X
Brief-Kind: builder

## SPEC
- `{spec}`

## PUBLISH
Finish with `PR_REMEDIATE=0 make pr`.
"""


def _spec_file(tmp_path: Path, text: str, name: str = "SPEC.md") -> Path:
    path = tmp_path / "ws" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "spec_text",
    [
        "# Lane X\n\n## Acceptance\n- refuses a brief without a spec\n",
        "# Lane X\n\n## (5) ACCEPTANCE TESTS\n\n| # | Test |\n|---|---|\n| A1 | refuses |\n",
        "# Lane X\n\n## Acceptance (auditor writes first)\n### Red\n1. the refusal test\n",
    ],
    ids=["list", "table", "nested-numbered"],
)
def test_builder_brief_naming_a_spec_with_acceptance_criteria_is_admitted(
    tmp_path: Path, spec_text: str
) -> None:
    _spec_file(tmp_path, spec_text)
    brief = _brief(tmp_path, _SPEC_BRIEF.format(spec="SPEC.md"))
    assert _spec(_launch(tmp_path, brief=brief))["brief"]["kind"] == "builder"


@pytest.mark.parametrize(
    ("spec_text", "reason"),
    [
        (None, "BRIEF_SPEC_UNREADABLE"),
        ("# Lane X\n\n## Change\n- do it\n", "BRIEF_SPEC_ACCEPTANCE_MISSING"),
        (
            "# Lane X\n\n## Acceptance\n- TBD\n\n## Notes\n- later\n",
            "BRIEF_SPEC_ACCEPTANCE_MISSING",
        ),
        (
            "# Lane X\n\n## Acceptance\n| # | Test |\n|---|---|\n| n/a | none |\n",
            "BRIEF_SPEC_ACCEPTANCE_MISSING",
        ),
    ],
    ids=["missing-file", "no-acceptance-heading", "placeholder-items", "placeholder-row"],
)
def test_builder_brief_spec_without_acceptance_criteria_is_refused(
    tmp_path: Path, spec_text: str | None, reason: str
) -> None:
    if spec_text is not None:
        _spec_file(tmp_path, spec_text)
    brief = _brief(tmp_path, _SPEC_BRIEF.format(spec="SPEC.md"))
    _refused(_launch(tmp_path, brief=brief), reason)


def test_builder_brief_without_a_spec_section_is_refused(tmp_path: Path) -> None:
    text = _SPEC_BRIEF.replace("## SPEC\n- `{spec}`\n\n", "")
    _refused(_launch(tmp_path, brief=_brief(tmp_path, text)), "BRIEF_SPEC_MISSING")


def test_an_auditor_acceptance_list_alone_is_neither_required_nor_enough(tmp_path: Path) -> None:
    _spec_file(tmp_path, "# Lane X\n\n## Acceptance\n- refuses a brief without a spec\n")
    with_spec = _brief(tmp_path, _SPEC_BRIEF.format(spec="SPEC.md"), "WITH_SPEC.md")
    assert "AUDITOR ACCEPTANCE" not in with_spec.read_text()
    assert _spec(_launch(tmp_path, brief=with_spec))["brief"]["kind"] == "builder"
    import cto_mode

    assert cto_mode.judge_brief(BUILDER, lambda _name: None)[0] == "BRIEF_SPEC_MISSING"


def test_a_spec_is_also_found_beside_the_brief(tmp_path: Path) -> None:
    (tmp_path / "lane").mkdir()
    (tmp_path / "lane" / "SPEC.md").write_text("## Acceptance\n- red then green\n", "utf-8")
    brief = _brief(tmp_path / "lane", _SPEC_BRIEF.format(spec="SPEC.md"))
    assert _spec(_launch(tmp_path, brief=brief))["brief"]["kind"] == "builder"


def test_judge_brief_without_a_spec_reader_fails_closed() -> None:
    import cto_mode

    text = _SPEC_BRIEF.format(spec="SPEC.md")
    assert cto_mode.judge_brief(text) == ("BRIEF_SPEC_UNREADABLE", "builder")
