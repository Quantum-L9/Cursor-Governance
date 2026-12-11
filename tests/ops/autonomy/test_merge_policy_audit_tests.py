"""Lane A4: merge_policy re-reads every audit test a PASS names, at the live head.

Spec: docs/campaigns/12-08-26/conformance-auditor/A4-evidence-bound-verdict.md. READY is refused
when a named audit test is absent, byte-changed, collected by no required check, or skipped /
xfailed / dropped from collection (in the file, by pytest options or by an ancestor conftest). The
witnesses of auditor-publication-bug-fix.md section 10: "builder leaves test bytes intact but
disables collection" and "merged tree loses the regression test". Every read is a fake.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import audit_verdict as av  # noqa: E402
import campaign_pack  # noqa: E402
import merge_policy as mp  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
PR = 9
HEAD = "e" * 40
TEST_PATH = "tests/ops/autonomy/test_widget_audit.py"
TEST_BYTES = b"def test_widget():\n    assert 1 + 1 == 2\n"
TEST_SHA = hashlib.sha256(TEST_BYTES).hexdigest()
REPO_MK = b"REPO_TEST_FAST_PATHS := \\\n\ttests/ops/autonomy \\\n\ttests/ops/memory\n"
PYPROJECT = (
    b'[tool.pytest.ini_options]\nnorecursedirs = ["_archived"]\n'
    b'addopts = "--import-mode=importlib"\n'
)


# --- CNV-25 fixture-only exception (CTO REMEDIATE 1920) ----------------------------------------
# A PASS is accepted only with verified l9-pr-audit skill evidence. No genuine bundle can conclude
# NO_FINDINGS until the Bind coordinate F-AUD-DCB is admitted, so the PASS fixture cites a marked
# synthetic NO_FINDINGS document. Only that marked document skips the skill's re-derivation;
# presence, digest, subject and outcome are still checked. This file's subject is the audit-test
# re-read. Removal trigger: F-AUD-DCB admitted and bound.
SYNTHETIC_MARK = "l9-test-synthetic-no-findings"
EVIDENCE_COMMIT = "9" * 40
EVIDENCE_DIGEST = "8" * 64
EVIDENCE_PATH = f"evidence/pr-{PR}/{HEAD}/swarm-audit.json"
EVIDENCE_LINE = f"Audit evidence: {REPO}:{EVIDENCE_PATH}@{EVIDENCE_COMMIT} sha256:{EVIDENCE_DIGEST}"
SYNTHETIC_DOC = json.dumps(
    {
        "fixture": SYNTHETIC_MARK,
        "repository": REPO,
        "pr_number": PR,
        "head_sha": HEAD,
        "evidence_binding": {"files": {}, "digest": EVIDENCE_DIGEST},
        "conclusion": {"outcome": "NO_FINDINGS", "findings": [], "blockers": []},
    }
).encode()


class _SyntheticOrigin:
    """Serves the synthetic document; every other read goes to the test's own reader."""

    def __init__(self, fallback: Any) -> None:
        self.fallback = fallback

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        if sha == EVIDENCE_COMMIT and path == EVIDENCE_PATH:
            return SYNTHETIC_DOC
        return None if self.fallback is None else self.fallback.file_bytes(repo, sha, path)


@pytest.fixture(autouse=True)
def _synthetic_skill_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    real_skill = av._swarm_audit()

    class Skill:
        @staticmethod
        def verify(root: Path) -> list[str]:
            doc = json.loads((root / "swarm-audit.json").read_text())
            return [] if doc.get("fixture") == SYNTHETIC_MARK else real_skill.verify(root)

    def reader_for(client: Any, reader: Any) -> Any:
        fallback = reader if reader is not None else client
        return _SyntheticOrigin(
            fallback if callable(getattr(fallback, "file_bytes", None)) else None
        )

    monkeypatch.setattr(av, "_reader_for", reader_for)
    monkeypatch.setattr(av, "_swarm_audit", lambda: Skill)


@pytest.fixture(autouse=True)
def _lane_spec_is_published(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        campaign_pack,
        "check",
        lambda repo, path, commit, client: campaign_pack.PackSpec(repo, path, commit),
    )


def _verdict(*tests: tuple[str, str]) -> dict[str, Any]:
    body = [
        f"AUDIT PASS {REPO}#{PR}@{HEAD}",
        "",
        "Auditor: auditor-1",
        f"Required CI at {HEAD}: 1/1 success",
        f"Lane spec: {REPO}:docs/campaigns/a4.md@{'f' * 40}",
        EVIDENCE_LINE,
        "",
        "Audit tests:",
        *[f"- {path} sha256:{sha}" for path, sha in tests],
    ]
    return {
        "id": 11,
        "created_at": "2026-12-08T02:00:00Z",
        "issue_url": f"https://api.github.com/repos/{REPO}/issues/{PR}",
        "body": "\n".join(body),
    }


class Fakes:
    """Verdict, checks and tree reads for one PR at ``HEAD``."""

    def __init__(self, files: dict[str, bytes], tests: tuple[tuple[str, str], ...] | None = None):
        self.files = files
        self.comments = [_verdict(*(tests if tests is not None else ((TEST_PATH, TEST_SHA),)))]
        self.read: list[str] = []

    # VerdictClient
    def pull_head(self, repo: str, pr: int) -> str:
        return HEAD

    def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
        return self.comments

    # ChecksClient
    def required_contexts(self, repo: str, pr: int) -> list[str]:
        return ["ci"]

    def context_states(self, repo: str, sha: str) -> dict[str, str]:
        return {"ci": "success"}

    # TreeClient
    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        assert sha == HEAD, "audit tests are read at the live head only"
        self.read.append(path)
        return self.files.get(path)


def _files(**extra: bytes) -> dict[str, bytes]:
    files = {"Repo.mk": REPO_MK, "pyproject.toml": PYPROJECT, TEST_PATH: TEST_BYTES}
    files.update({k.replace("__", "/").replace("_DOT_", "."): v for k, v in extra.items()})
    return files


def _evaluate(fakes: Fakes, **kwargs: Any) -> mp.Precondition:
    return mp.evaluate(
        REPO, PR, HEAD, verdict_client=fakes, checks_client=fakes, tree_client=fakes, **kwargs
    )


def _codes(result: mp.Precondition) -> list[str]:
    return [finding.code for finding in result.findings]


# ------------------------------------------------- READY when every named test holds


def test_ready_when_every_named_audit_test_holds() -> None:
    fakes = Fakes(_files())
    result = _evaluate(fakes)
    assert result.met, result.findings
    assert TEST_PATH in fakes.read


def test_a_pass_with_no_audit_tests_reads_no_tree() -> None:
    fakes = Fakes(_files(), tests=())
    fakes.comments[0]["body"] = fakes.comments[0]["body"].replace(
        "Audit tests:", "Audit tests: none"
    )
    result = _evaluate(fakes)
    assert result.met, result.findings
    assert fakes.read == []


# ------------------------------------------------- one negative per refusal


def test_absent_at_head_refuses() -> None:
    """Also the witness 'merged tree loses the regression test'."""
    files = _files()
    del files[TEST_PATH]
    assert _codes(_evaluate(Fakes(files))) == [mp.AUDIT_TEST_MISSING]


def test_byte_changed_refuses() -> None:
    files = _files()
    files[TEST_PATH] = TEST_BYTES.replace(b"== 2", b"== 2 or True")
    assert _codes(_evaluate(Fakes(files))) == [mp.AUDIT_TEST_CHANGED]


def test_uncollected_by_required_ci_refuses() -> None:
    path = "tests/governance/test_widget_audit.py"
    files = _files()
    files[path] = TEST_BYTES
    assert _codes(_evaluate(Fakes(files, tests=((path, TEST_SHA),)))) == [mp.AUDIT_TEST_UNCOLLECTED]


def test_a_norecursedirs_directory_is_uncollected() -> None:
    path = "tests/ops/autonomy/_archived/test_widget_audit.py"
    files = _files()
    files[path] = TEST_BYTES
    assert _codes(_evaluate(Fakes(files, tests=((path, TEST_SHA),)))) == [mp.AUDIT_TEST_UNCOLLECTED]


def test_a_non_test_file_name_is_uncollected() -> None:
    path = "tests/ops/autonomy/widget_audit_helpers.py"
    files = _files()
    files[path] = TEST_BYTES
    assert _codes(_evaluate(Fakes(files, tests=((path, TEST_SHA),)))) == [mp.AUDIT_TEST_UNCOLLECTED]


@pytest.mark.parametrize(
    "marker",
    [
        b"import pytest\n\n@pytest.mark.skip(reason='later')\n",
        b"import pytest\n\npytestmark = pytest.mark.xfail(strict=False)\n",
        b"import pytest\n\npytest.skip('off', allow_module_level=True)\n",
        b"__test__ = False\n",
        b"import unittest\n\n@unittest.skip('off')\n",
    ],
)
def test_a_skip_or_xfail_marker_in_the_file_refuses(marker: bytes) -> None:
    data = marker + TEST_BYTES
    files = _files()
    files[TEST_PATH] = data
    tests = ((TEST_PATH, hashlib.sha256(data).hexdigest()),)
    assert _codes(_evaluate(Fakes(files, tests=tests))) == [mp.AUDIT_TEST_DISABLED]


@pytest.mark.parametrize(
    ("conftest", "source"),
    [
        ("conftest.py", b'collect_ignore = ["tests/ops/autonomy/test_widget_audit.py"]\n'),
        ("tests/ops/autonomy/conftest.py", b'collect_ignore = ["test_widget_audit.py"]\n'),
        ("tests/conftest.py", b'collect_ignore_glob = ["ops/*/test_*_audit.py"]\n'),
        ("tests/ops/conftest.py", b'collect_ignore = []\ncollect_ignore.append("autonomy")\n'),
        (
            "tests/ops/autonomy/conftest.py",
            b"def pytest_collection_modifyitems(items):\n    items[:] = []\n",
        ),
        ("conftest.py", b"def pytest_ignore_collect(collection_path):\n    return True\n"),
    ],
)
def test_builder_keeps_bytes_but_disables_collection_in_a_conftest(
    conftest: str, source: bytes
) -> None:
    files = _files()
    files[conftest] = source
    assert _codes(_evaluate(Fakes(files))) == [mp.AUDIT_TEST_DISABLED]


@pytest.mark.parametrize(
    "addopts",
    [
        "--ignore=tests/ops/autonomy/test_widget_audit.py",
        "--ignore tests/ops/autonomy",
        "--deselect tests/ops/autonomy/test_widget_audit.py::test_widget",
        "--ignore-glob=tests/ops/*/test_*_audit.py",
    ],
)
def test_builder_disables_collection_through_pytest_options(addopts: str) -> None:
    files = _files()
    files["pyproject.toml"] = f'[tool.pytest.ini_options]\naddopts = "{addopts}"\n'.encode()
    assert _codes(_evaluate(Fakes(files))) == [mp.AUDIT_TEST_DISABLED]


def test_an_unrelated_conftest_ignore_does_not_refuse() -> None:
    files = _files()
    files["conftest.py"] = b'collect_ignore = ["skills/other/self_test.py"]\n'
    assert _evaluate(Fakes(files)).met


def test_an_unreadable_tree_refuses() -> None:
    class Broken(Fakes):
        def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
            if path == TEST_PATH:
                raise RuntimeError("HTTP 502")
            return super().file_bytes(repo, sha, path)

    assert _codes(_evaluate(Broken(_files()))) == [mp.AUDIT_TEST_UNREADABLE]


def test_an_unparseable_conftest_refuses() -> None:
    files = _files()
    files["tests/conftest.py"] = b"def broken(:\n"
    assert _codes(_evaluate(Fakes(files))) == [mp.AUDIT_TEST_DISABLED]


def test_the_verdict_client_reads_the_tree_when_no_tree_client_is_given() -> None:
    fakes = Fakes({**_files(), TEST_PATH: b"changed"})
    result = mp.evaluate(REPO, PR, HEAD, verdict_client=fakes, checks_client=fakes)
    assert _codes(result) == [mp.AUDIT_TEST_CHANGED]


def test_an_intentionally_failing_criterion_never_reaches_ready() -> None:
    fakes = Fakes(_files())
    fakes.comments[0]["body"] += " expect:fail"
    result = _evaluate(fakes)
    assert not result.met
    assert _codes(result) == [mp.VERDICT_MISSING]


# ------------------------------------------------- the collectors are the coverage guard's


def _guard() -> Any:
    path = REPO_ROOT / "tests" / "ops" / "scripts" / "test_required_ci_collects_all_tests.py"
    spec = importlib.util.spec_from_file_location("_coverage_guard_for_a4", path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def test_collectors_match_the_coverage_guard_on_this_tree() -> None:
    guard = _guard()
    repo_mk = (REPO_ROOT / mp.REPO_MK).read_text(encoding="utf-8")
    workflow = (REPO_ROOT / mp.GOVERNANCE_SELF_CHECK).read_text(encoding="utf-8")
    assert mp.fast_paths(repo_mk) == guard._fast_paths(REPO_ROOT)
    assert mp.self_check_paths(workflow) == guard._governance_self_check_paths(REPO_ROOT)
    assert mp.GOVERNANCE_SELF_CHECK_PATHS == guard.GOVERNANCE_SELF_CHECK_PATHS
    assert mp.TEST_FILE_PATTERNS == guard.TEST_FILE_PATTERNS


# ------------------------------------------------- the REST tree client


def test_rest_tree_client(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = {
        "present.py": subprocess.CompletedProcess([], 0, b"bytes", b""),
        "absent.py": subprocess.CompletedProcess([], 1, b"", b"gh: Not Found (HTTP 404)"),
        "broken.py": subprocess.CompletedProcess([], 1, b"", b"gh: Server Error (HTTP 502)"),
    }
    calls: list[list[str]] = []

    def fake_run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        calls.append(argv)
        return answers[argv[-1].split("/")[-1].split("?")[0]]

    monkeypatch.setattr(mp.subprocess, "run", fake_run)
    tree = mp.GhRestTree()
    assert tree.file_bytes(REPO, HEAD, "present.py") == b"bytes"
    assert tree.file_bytes(REPO, HEAD, "absent.py") is None
    with pytest.raises(RuntimeError, match="502"):
        tree.file_bytes(REPO, HEAD, "broken.py")
    assert calls[0][-1] == f"repos/{REPO}/contents/present.py?ref={HEAD}"
    assert "Accept: application/vnd.github.raw" in calls[0]


def test_a_pass_that_supersedes_a_fail_is_not_ready() -> None:
    """CTO ruling CA-D17 (M-A4-4): until lane A3's verified auditor identity lands, the Auditor:
    line and the Grant: id are self-declared, so a supersede never clears a FAIL. The grammar
    parses and verify() accepts the supersede; merge_policy fails closed."""
    fail = _verdict()
    fail["id"] = 10
    fail["created_at"] = "2026-12-08T01:59:00Z"
    fail["body"] = fail["body"].replace("AUDIT PASS", "AUDIT FAIL").split("Audit tests:")[0]
    fakes = Fakes(_files())
    fakes.comments[0]["body"] += "\nSupersedes: 10\nGrant: CA-D15 — the scope-only finding"
    fakes.comments.insert(0, fail)
    result = _evaluate(fakes)
    assert not result.met
    assert _codes(result) == [mp.SUPERSEDE_IDENTITY_UNVERIFIED]
    assert result.verdict_comment == 11
    # Without the supersede the two verdicts contradict: never READY either way.
    fakes.comments[1]["body"] = fakes.comments[1]["body"].split("\nSupersedes: 10")[0]
    assert not _evaluate(fakes).met


def test_a_supersede_whose_target_cannot_be_read_back_is_not_ready() -> None:
    record = av.VerdictRecord(
        repo=REPO,
        pr=PR,
        head_sha=HEAD,
        verdict="PASS",
        auditor="auditor-1",
        comment_id=11,
        issued_at="2026-12-08T02:00:00Z",
        supersedes=10,
        grant=av.Grant("CA-D15", "scope"),
    )

    class Unreadable:
        def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
            raise RuntimeError("HTTP 502")

    finding = mp._supersede_finding(REPO, PR, record, Unreadable())  # type: ignore[arg-type]
    assert finding is not None and finding.code == mp.SUPERSEDE_IDENTITY_UNVERIFIED


# ------------------------------------------------- the pytest configuration in force (M-A4-4 F2)


@pytest.mark.parametrize("addopts", ["-k 'not widget'", "-m slow", "-knot_widget", "-mslow"])
def test_a_keyword_or_marker_selection_in_addopts_refuses(addopts: str) -> None:
    files = _files()
    files["pyproject.toml"] = f'[tool.pytest.ini_options]\naddopts = "{addopts}"\n'.encode()
    assert _codes(_evaluate(Fakes(files))) == [mp.AUDIT_TEST_DISABLED]


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("pytest.ini", "[pytest]\naddopts = --ignore=tests/ops/autonomy/test_widget_audit.py\n"),
        ("pytest.ini", ""),
        (".pytest.ini", "[pytest]\n"),
        ("tox.ini", "[pytest]\naddopts = -q\n"),
        ("setup.cfg", "[tool:pytest]\naddopts = -q\n"),
    ],
)
def test_a_non_pyproject_configuration_in_force_refuses(name: str, text: str) -> None:
    files = _files()
    files[name] = text.encode()
    if name in ("tox.ini", "setup.cfg"):
        # pyproject.toml takes precedence only when it carries a pytest table
        files["pyproject.toml"] = b'[project]\nname = "x"\n'
    result = _evaluate(Fakes(files))
    assert _codes(result) == [mp.AUDIT_TEST_UNREADABLE]
    assert name in result.findings[0].detail


def test_a_pyproject_table_outranks_tox_and_setup_cfg() -> None:
    files = _files()
    files["tox.ini"] = b"[pytest]\naddopts = --ignore=tests\n"
    files["setup.cfg"] = b"[tool:pytest]\naddopts = --ignore=tests\n"
    assert _evaluate(Fakes(files)).met


def test_tox_and_setup_cfg_without_a_pytest_section_are_not_the_configuration() -> None:
    files = _files()
    files["pyproject.toml"] = b'[project]\nname = "x"\n'
    files["tox.ini"] = b"[tox]\nenvlist = py312\n"
    files["setup.cfg"] = b"[metadata]\nname = x\n"
    assert _evaluate(Fakes(files)).met


def test_an_unparseable_configuration_refuses() -> None:
    files = _files()
    files["pyproject.toml"] = b"[tool.pytest.ini_options\n"
    assert _codes(_evaluate(Fakes(files))) == [mp.AUDIT_TEST_UNREADABLE]


def test_a_later_plain_pass_does_not_launder_a_superseded_fail() -> None:
    """M-A4-5 F3: FAIL -> granted superseding PASS -> plain PASS at the same head is not READY."""
    fail = _verdict()
    fail["id"] = 9
    fail["created_at"] = "2026-12-08T01:58:00Z"
    fail["body"] = fail["body"].replace("AUDIT PASS", "AUDIT FAIL").split("Audit tests:")[0]
    granted = _verdict((TEST_PATH, TEST_SHA))
    granted["id"] = 10
    granted["created_at"] = "2026-12-08T01:59:00Z"
    granted["body"] += "\nSupersedes: 9\nGrant: CA-D15 — the scope-only finding"
    fakes = Fakes(_files())
    fakes.comments[:0] = [fail, granted]
    result = _evaluate(fakes)
    assert _codes(result) == [mp.SUPERSEDE_IDENTITY_UNVERIFIED]
    assert result.verdict_comment == 11


def test_a_pass_with_no_supersede_anywhere_is_ready() -> None:
    fakes = Fakes(_files())
    assert (
        mp._supersede_finding(REPO, PR, mp.audit_verdict.parse_comment(fakes.comments[0]), fakes)
        is None
    )  # type: ignore[arg-type]


# ------------------------------------------------- CG-MP1: literal node --test recipe lines

NODE_TEST = "tests/unit/widget-audit.test.ts"
NODE_BYTES = b"import test from 'node:test';\ntest('widget', () => {});\n"
NODE_SHA = hashlib.sha256(NODE_BYTES).hexdigest()
NODE_REPO_MK = (
    b"repo-test-fast: ## Bounded PR selection\n"
    b"\tL9_MEMORY_MODE=disabled node --import tsx --test --test-timeout=240000 "
    b"tests/unit/other.test.ts " + NODE_TEST.encode() + b"\n"
    b"\n"
    b"\t# a recipe comment\n"
    b"\tL9_MEMORY_MODE=disabled node --import tsx --test --test-timeout=600000 "
    b"--test-concurrency=1 \\\n\t\ttests/unit/continued.test.ts\n"
    b"\n"
    b"repo-test: ## Whole suite\n"
    b"\tnode --test tests/unit/whole-suite-only.test.ts\n"
)


def _node_files(**extra: bytes) -> dict[str, bytes]:
    files = {"Repo.mk": NODE_REPO_MK, NODE_TEST: NODE_BYTES}
    files.update(extra)
    return files


def test_recipe_reader_collects_literal_node_test_lines() -> None:
    assert mp.recipe_test_paths(NODE_REPO_MK.decode()) == [
        "tests/unit/other.test.ts",
        NODE_TEST,
        "tests/unit/continued.test.ts",
    ]


def test_a_file_a_literal_node_test_recipe_line_names_is_collected() -> None:
    """Website-Bot #446: the file Repo.mk's repo-test-fast recipe runs is not uncollected."""
    result = _evaluate(Fakes(_node_files(), tests=((NODE_TEST, NODE_SHA),)))
    assert result.met, result.findings


def test_a_file_not_in_the_recipe_stays_uncollected() -> None:
    for path in ("tests/unit/absent.test.ts", "tests/unit/whole-suite-only.test.ts"):
        files = _node_files(**{path: NODE_BYTES})
        result = _evaluate(Fakes(files, tests=((path, NODE_SHA),)))
        assert _codes(result) == [mp.AUDIT_TEST_UNCOLLECTED], path


@pytest.mark.parametrize(
    "line",
    [
        "node --test --test-name-pattern=widget {f}",
        "node --test --test-only {f}",
        "node --test --test-shard=1/2 {f}",
        "node --test --unknown-flag {f}",
        "node --test $(TESTS) {f}",
        "node --test tests/unit/*.test.ts {f}",
        "node --test tests/unit {f}",
        "node --test {f} && true",
        "node --test {f} | tee log",
        "node --test 'unterminated {f}",
        "npx node --test {f}",
        "node {f}",
        "$(NODE) --test {f}",
    ],
)
def test_an_unprovable_recipe_line_fails_closed(line: str) -> None:
    repo_mk = f"repo-test-fast:\n\t{line.format(f=NODE_TEST)}\n".encode()
    assert mp.recipe_test_paths(repo_mk.decode()) == []
    result = _evaluate(Fakes(_node_files(**{"Repo.mk": repo_mk}), tests=((NODE_TEST, NODE_SHA),)))
    assert _codes(result) == [mp.AUDIT_TEST_UNCOLLECTED]


@pytest.mark.parametrize(
    "body",
    [
        b"test.skip('widget', () => {});\n",
        b"test('widget', { skip: true }, () => {});\n",
        b"describe.todo('widget');\n",
        # NM1: node:test runtime disabling on any test-context name, and the option shorthand.
        b"test('widget', (t) => {\n  t.skip();\n});\n",
        b"test('widget', (t) => {\n  t.skip('later');\n});\n",
        b"test('widget', async (context) => {\n  context.todo();\n});\n",
        b"const skip = true;\ntest('widget', { skip }, () => {});\n",
        b"const todo = 'later';\ntest('widget', { timeout: 5, todo }, () => {});\n",
        b"test('widget', { skip: 'reason' }, () => {});\n",
        b"test('widget', { todo:true }, () => {});\n",
    ],
)
def test_a_skipped_node_test_is_disabled(body: bytes) -> None:
    sha = hashlib.sha256(body).hexdigest()
    result = _evaluate(Fakes(_node_files(**{NODE_TEST: body}), tests=((NODE_TEST, sha),)))
    assert _codes(result) == [mp.AUDIT_TEST_DISABLED]


@pytest.mark.parametrize(
    "body",
    [
        # NM2: an explicitly enabled test, in Biome's formatting and its variants, holds.
        b"test('widget', { skip: false }, () => {});\n",
        b"test('widget', { skip: false, timeout: 5 }, () => {});\n",
        b"test('widget', { todo: false }, () => {});\n",
        b"test('widget', {\n  skip:   false,\n  todo:false,\n}, () => {});\n",
    ],
)
def test_an_explicitly_enabled_node_test_holds(body: bytes) -> None:
    sha = hashlib.sha256(body).hexdigest()
    result = _evaluate(Fakes(_node_files(**{NODE_TEST: body}), tests=((NODE_TEST, sha),)))
    assert result.met, result.findings


def test_the_repo_test_fast_paths_variable_is_unchanged() -> None:
    """REPO_TEST_FAST_PATHS still collects pytest roots, alone and beside a node recipe."""
    assert mp.fast_paths(REPO_MK.decode()) == ["tests/ops/autonomy", "tests/ops/memory"]
    assert mp.recipe_test_paths(REPO_MK.decode()) == []
    assert _evaluate(Fakes(_files())).met
    both = REPO_MK + b"\n" + NODE_REPO_MK
    files = _files(**{"Repo.mk": both})
    files[NODE_TEST] = NODE_BYTES
    assert _evaluate(Fakes(files)).met
    assert _evaluate(Fakes(files, tests=((NODE_TEST, NODE_SHA),))).met
    path = "tests/governance/test_widget_audit.py"
    files[path] = TEST_BYTES
    assert _codes(_evaluate(Fakes(files, tests=((path, TEST_SHA),)))) == [mp.AUDIT_TEST_UNCOLLECTED]


# ------------------------------------------------- CG-MP2: the disabled check covers the PR change

BASE = "b" * 40
FOREIGN_TODO = (
    b'void test("another lane\'s open finding", {\n'
    b'  todo: "C11-L7-F04: an open finding witness, already on the base branch",\n'
    b"}, () => {\n  assert.ok(true);\n});\n"
)
BASE_FILE = (
    b"import test from 'node:test';\nimport assert from 'node:assert/strict';\n\n" + FOREIGN_TODO
)
AUDIT_BLOCK = (
    b'\nvoid test("AUDIT-1: the audit criterion", () => {\n  assert.equal(1 + 1, 2);\n});\n'
)


class BaseFakes(Fakes):
    """``Fakes`` that also serve files at the merge base, and report that merge base."""

    def __init__(self, files: dict[str, bytes], base_files: dict[str, bytes], **kwargs: Any):
        super().__init__(files, **kwargs)
        self.base_files = base_files

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        if sha == BASE:
            self.read.append(f"{BASE}:{path}")
            return self.base_files.get(path)
        return super().file_bytes(repo, sha, path)


class MergeBase:
    """``MergeFacts`` whose optional ``merge_base`` names ``BASE`` (or raises)."""

    def __init__(self, error: Exception | None = None):
        self.error = error

    def merge_base(self, repo: str, pr: int, head: str) -> str:
        assert head == HEAD
        if self.error is not None:
            raise self.error
        return BASE


def _scoped(head_body: bytes, base_body: bytes | None = BASE_FILE, facts: Any = None) -> list[str]:
    sha = hashlib.sha256(head_body).hexdigest()
    base_files = {} if base_body is None else {NODE_TEST: base_body}
    fakes = BaseFakes(_node_files(**{NODE_TEST: head_body}), base_files, tests=((NODE_TEST, sha),))
    result = _evaluate(fakes, merge_facts=MergeBase() if facts is None else facts)
    return _codes(result)


def test_a_foreign_todo_beside_an_enabled_audit_block_holds() -> None:
    """Website-Bot #450: an open-finding todo already on the base is not the audit test."""
    assert _scoped(BASE_FILE + AUDIT_BLOCK) == []
    # The same file with no merge base to compare against is scanned whole and refused.
    assert _scoped(BASE_FILE + AUDIT_BLOCK, facts=object()) == [mp.AUDIT_TEST_DISABLED]


@pytest.mark.parametrize(
    "block",
    [
        b'\nvoid test("AUDIT-1", { todo: "later" }, () => {});\n',
        b'\nvoid test("AUDIT-1", (t) => {\n  t.skip();\n});\n',
        b'\nvoid test("AUDIT-1", async (context) => {\n  context.todo("x");\n});\n',
        b'\nconst skip = true;\nvoid test("AUDIT-1", { skip }, () => {});\n',
        b'\ndescribe.skip("AUDIT-1", () => {\n  test("inner", () => {});\n});\n',
        b'\nfor (const name of ["a", "b"]) {\n  test(name, { skip: name }, () => {});\n}\n',
        b'\ntest\n  .skip("AUDIT-1", () => {});\n',
    ],
)
def test_a_disabled_audit_block_is_refused(block: bytes) -> None:
    assert _scoped(BASE_FILE + block) == [mp.AUDIT_TEST_DISABLED]


def test_a_base_block_the_pr_disables_is_refused() -> None:
    base = BASE_FILE + AUDIT_BLOCK
    head = BASE_FILE + AUDIT_BLOCK.replace(
        b'criterion", () =>', b'criterion", { skip: true }, () =>'
    )
    assert _scoped(head, base) == [mp.AUDIT_TEST_DISABLED]


def test_a_foreign_todo_the_pr_changes_is_in_scope() -> None:
    head = BASE_FILE.replace(b"already on the base branch", b"reworded by this PR") + AUDIT_BLOCK
    assert _scoped(head) == [mp.AUDIT_TEST_DISABLED]


@pytest.mark.parametrize(
    "head",
    [
        # Unlocatable: an unterminated template literal, then an unbalanced bracket.
        BASE_FILE + AUDIT_BLOCK + b"const note = `open\n",
        BASE_FILE + AUDIT_BLOCK + b"void test('x', () => {\n",
    ],
)
def test_an_unlocatable_block_falls_back_to_the_whole_file(head: bytes) -> None:
    assert _scoped(head) == [mp.AUDIT_TEST_DISABLED]


def test_an_unlocatable_base_or_merge_base_falls_back_to_the_whole_file() -> None:
    head = BASE_FILE + AUDIT_BLOCK
    assert _scoped(head, BASE_FILE + b"const broken = 'open\n") == [mp.AUDIT_TEST_DISABLED]
    assert _scoped(head, facts=MergeBase(RuntimeError("compare failed"))) == [
        mp.AUDIT_TEST_DISABLED
    ]


def test_a_file_new_at_the_head_is_scanned_whole() -> None:
    assert _scoped(BASE_FILE + AUDIT_BLOCK, base_body=None) == [mp.AUDIT_TEST_DISABLED]
    assert _scoped(AUDIT_BLOCK, base_body=None) == []


def test_the_finding_names_its_scope() -> None:
    sha = hashlib.sha256(BASE_FILE + b"\nvoid test('A', { todo: 'x' }, () => {});\n").hexdigest()
    files = _node_files(**{NODE_TEST: BASE_FILE + b"\nvoid test('A', { todo: 'x' }, () => {});\n"})
    fakes = BaseFakes(files, {NODE_TEST: BASE_FILE}, tests=((NODE_TEST, sha),))
    (finding,) = _evaluate(fakes, merge_facts=MergeBase()).findings
    assert f"code the PR adds or changes since merge base {BASE}" in finding.detail


def test_js_top_level_chunks() -> None:
    source = (
        "import x from 'y';\n"
        "const s = 'a ) ] } b';\n"
        'const d = "{ not a block";\n'
        "const t = `tick ${ { a: [1, 2] }.a } ) and ${`nested ${x}`}`;\n"
        "const r = /[)\\]}]+/g; const half = 4 / 2;\n"
        "/* a ) comment */\n"
        "// another ) comment\n"
        "test('x', () => {\n  const y = { a: 1 };\n  return y;\n});\n"
    )
    chunks = mp.js_top_level_chunks(source)
    assert chunks is not None
    assert chunks[-1].startswith("test('x', () => {") and chunks[-1].endswith("})")
    assert "const half = 4 / 2" in chunks
    for broken in ("test('x', () => {", "const s = 'open", "/* open", "const t = `open", "a)"):
        assert mp.js_top_level_chunks(broken) is None, broken


# AUDITOR-SECTION-BEGIN (audit of #1718 @196e1554ef6999126acae114af35287c70e4e9aa)
# A disabling options value declared in a top-level chunk that is already on the base branch is
# applied to an audit test by a reference in code the PR adds or changes. The reference carries no
# skip/todo token, so a scan limited to changed chunks finds nothing while node:test still skips
# (or todo-marks) the audit test. Website-Bot's tests/unit/c11-enforcement-lifecycle.test.ts:578 at
# f990a4be7ea0123c241cce2420ca65ddbb3d202e already carries this shape (needsPresentationSchema()
# returning { skip: ... }). The whole-file scan before CG-MP2 refused it; the scoped scan must too.

_AUD_BASE_OPTIONS_HELPER = BASE_FILE + (
    b"const offWhenMissing = (): { skip?: string } =>\n"
    b'  existsSync("absent") ? {} : { skip: "NOT_RUN: awaiting an input" };\n'
)
_AUD_BASE_OPTIONS_OBJECT = BASE_FILE + b'const pending = { todo: "C11-L7-F09: open finding" };\n'


@pytest.mark.parametrize(
    ("base", "block"),
    [
        (
            _AUD_BASE_OPTIONS_HELPER,
            b'\nvoid test("AUDIT-1: the audit criterion", offWhenMissing(), () => {\n'
            b"  assert.equal(1 + 1, 2);\n});\n",
        ),
        (
            _AUD_BASE_OPTIONS_OBJECT,
            b'\nvoid test("AUDIT-1: the audit criterion", pending, () => {\n'
            b"  assert.equal(1 + 1, 2);\n});\n",
        ),
    ],
    ids=["base-helper-returns-skip", "base-object-carries-todo"],
)
def test_aud_1718_a_base_disabling_option_applied_by_pr_code_is_refused(
    base: bytes, block: bytes
) -> None:
    assert _scoped(base + block, base) == [mp.AUDIT_TEST_DISABLED]


def test_aud_1718_a_pr_reference_to_a_base_disabling_option_on_an_audit_block_is_refused() -> None:
    """The builder rebinds the auditor's enabled block to the base helper: refused."""
    base = _AUD_BASE_OPTIONS_HELPER + AUDIT_BLOCK
    head = _AUD_BASE_OPTIONS_HELPER + AUDIT_BLOCK.replace(
        b'criterion", () =>', b'criterion", offWhenMissing(), () =>'
    )
    assert _scoped(head, base) == [mp.AUDIT_TEST_DISABLED]


# AUDITOR-SECTION-END


# AUDITOR-SECTION-2-BEGIN (audit of #1732 @338969878bdd5e03311dd53462dd0a6c6659899f)
# MP2-FIX taints a name only when a single top-level chunk both binds it and carries the
# disabling form. A binding the first-name regex does not read (a second declarator, a
# destructuring pattern) or a declaration that js_top_level_chunks splits at a top-level newline
# after `=>` (the Website-Bot needsPresentationSchema shape) still escapes the scoped scan.


@pytest.mark.parametrize(
    ("base_tail", "use"),
    [
        (
            b'const ready = true, offWhenMissing = { skip: "NOT_RUN: awaiting an input" };\n',
            b"offWhenMissing",
        ),
        (
            b"const { offWhenMissing } = "
            b'{ offWhenMissing: { skip: "NOT_RUN: awaiting an input" } };\n',
            b"offWhenMissing",
        ),
        (
            b'const offWhenMissing = () =>\n  ({ skip: "NOT_RUN: awaiting an input" });\n',
            b"offWhenMissing()",
        ),
    ],
    ids=["second-declarator", "destructuring", "arrow-split-at-newline"],
)
def test_aud_1732_a_base_disabling_binding_in_any_declaration_form_is_refused(
    base_tail: bytes, use: bytes
) -> None:
    base = BASE_FILE + base_tail
    block = b'\nvoid test("AUDIT-1: the audit criterion", ' + use + b", () => {});\n"
    assert _scoped(base + block, base) == [mp.AUDIT_TEST_DISABLED]


# AUDITOR-SECTION-2-END


# AUDITOR-SECTION-3-BEGIN (audit of #1732 @3cb8a8b123c1ad75c713351e286648d0c6c25243)
# A base binding built by spreading a tainted base object (`const off = { ...base }`) carries the
# disabling option, but `_refers_to` excludes a name preceded by `.`, so `...base` is not read as a
# reference and `off` is never tainted. The whole-file scan before CG-MP2 refused this file.


def test_aud_1732_a_spread_of_a_base_disabling_object_is_refused() -> None:
    base = BASE_FILE + (
        b'const pending = { skip: "NOT_RUN: awaiting an input" };\n'
        b"const offWhenMissing = { ...pending, timeout: 5000 };\n"
    )
    block = b'\nvoid test("AUDIT-1: the audit criterion", offWhenMissing, () => {});\n'
    assert _scoped(base + block, base) == [mp.AUDIT_TEST_DISABLED]


# AUDITOR-SECTION-3-END
