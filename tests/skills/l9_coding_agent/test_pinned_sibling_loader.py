"""PINNED-SIBLING-LOADER: the authority's admission module loads WITH its sibling modules.

``check_admission_closure.py`` imports ``admission_runtime``, ``admission_errors`` and the
``legacy`` subpackage from its own ``scripts/`` directory (Quantum-L9/.github #373). The verifier
used to load it as one file, so every load failed ``ADMISSION_RESOLVER_UNAVAILABLE``. These cases
run against a real git authority built here (no network): siblings come from the same pinned
commit, hash-verified through ``PinnedTree``; a sibling missing from the pin fails closed with the
missing module named; a working-copy file is never used; nothing leaks into ``sys.modules`` or
``sys.meta_path``.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "skills" / "l9-coding-agent" / "scripts" / "verify_canonical_binding.py"
_SPEC = importlib.util.spec_from_file_location("pinned_sibling_loader_verifier", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
verifier = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = verifier
_SPEC.loader.exec_module(verifier)

SCRIPTS = Path(verifier.SELECTOR_EVALUATOR_PATH).parent

MAIN = '''\
"""Stand-in for check_admission_closure.py: imports siblings the way the real one does."""

import admission_runtime as runtime
from admission_errors import SelectorError
from legacy.selector_mirror import parse_selector, select_payload


class Tree:
    def __init__(self, repo, revision):
        self.repo, self.revision = repo, revision


def release_versions(tree):
    return runtime.versions()


def release_status(tree, version):
    return runtime.status_of(version)


def admission_commit(repo, main, version):
    import admission_runtime  # a function-level sibling import, executed after the load

    return admission_runtime.COMMIT
'''
RUNTIME = """\
import yaml

COMMIT = "c0ffee"


def versions():
    return ["v1.0.0"]


def status_of(version):
    return "ADMITTED"
"""
ERRORS = "class SelectorError(Exception):\n    pass\n"
LEGACY_INIT = ""
MIRROR = """\
from admission_errors import SelectorError


def parse_selector(text):
    return text


def select_payload(selector, payload):
    return payload
"""
FILES = {
    "check_admission_closure.py": MAIN,
    "admission_runtime.py": RUNTIME,
    "admission_errors.py": ERRORS,
    "legacy/__init__.py": LEGACY_INIT,
    "legacy/selector_mirror.py": MIRROR,
}


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def authority(tmp_path: Path, files: dict[str, str]) -> tuple[Path, str]:
    root = tmp_path / "authority"
    root.mkdir()
    git(root, "init", "-q")
    for name, text in files.items():
        path = root / SCRIPTS / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "law")
    return root, git(root, "rev-parse", "HEAD")


@pytest.fixture(autouse=True)
def _fresh_caches() -> None:
    verifier._ADMISSION_RESOLVERS.clear()
    verifier._EVALUATORS.clear()


def blocked(call) -> verifier.Outcome:
    with pytest.raises(verifier.Outcome) as caught:
        call()
    return caught.value


def test_a_pinned_multi_module_skill_loads_and_exposes_the_api(tmp_path: Path) -> None:
    root, revision = authority(tmp_path, FILES)
    resolver = verifier._admission_resolver(root, revision)
    assert [n for n in verifier._ADMISSION_RESOLVER_API if getattr(resolver, n, None)] == list(
        verifier._ADMISSION_RESOLVER_API
    )
    assert resolver.release_versions(None) == ["v1.0.0"]
    assert resolver.release_status(None, "v1.0.0") == "ADMITTED"


def test_a_function_level_sibling_import_still_resolves_after_the_load(tmp_path: Path) -> None:
    root, revision = authority(tmp_path, FILES)
    resolver = verifier._admission_resolver(root, revision)
    assert resolver.admission_commit(root, "main", "v1.0.0") == "c0ffee"


def test_the_load_leaks_nothing_into_sys_modules_or_meta_path(tmp_path: Path) -> None:
    root, revision = authority(tmp_path, FILES)
    modules, finders = set(sys.modules), list(sys.meta_path)
    verifier._admission_resolver(root, revision)
    assert list(sys.meta_path) == finders
    added = set(sys.modules) - modules
    assert not [n for n in added if "admission" in n or n.startswith("legacy")], added
    for plain in ("admission_runtime", "admission_errors", "legacy"):
        assert plain not in sys.modules


def test_two_revisions_stay_apart(tmp_path: Path) -> None:
    root, first = authority(tmp_path, FILES)
    path = root / SCRIPTS / "admission_runtime.py"
    path.write_text(RUNTIME.replace('"c0ffee"', '"deadbeef"'), encoding="utf-8")
    git(root, "add", "-A")
    git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "next")
    second = git(root, "rev-parse", "HEAD")
    old = verifier._admission_resolver(root, first)
    new = verifier._admission_resolver(root, second)
    assert old.admission_commit(root, "main", "v") == "c0ffee"
    assert new.admission_commit(root, "main", "v") == "deadbeef"


def test_a_sibling_missing_from_the_pinned_tree_fails_closed_naming_it(tmp_path: Path) -> None:
    files = {k: v for k, v in FILES.items() if k != "admission_runtime.py"}
    root, revision = authority(tmp_path, files)
    out = blocked(lambda: verifier._admission_resolver(root, revision))
    assert (out.status, out.reason) == ("BLOCKED", "ADMISSION_RESOLVER_UNAVAILABLE")
    assert out.detail["module"] == "admission_runtime"


def test_a_missing_subpackage_member_fails_closed_naming_it(tmp_path: Path) -> None:
    files = {k: v for k, v in FILES.items() if k != "legacy/selector_mirror.py"}
    root, revision = authority(tmp_path, files)
    out = blocked(lambda: verifier._admission_resolver(root, revision))
    assert out.reason == "ADMISSION_RESOLVER_UNAVAILABLE"
    assert "selector_mirror" in str(out.detail["error"])


def test_a_sibling_only_in_the_working_copy_is_never_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = {k: v for k, v in FILES.items() if k != "admission_errors.py"}
    root, revision = authority(tmp_path, files)
    # present in the working copy and importable by name, but never committed to the pin
    (root / SCRIPTS / "admission_errors.py").write_text(ERRORS, encoding="utf-8")
    monkeypatch.syspath_prepend(str(root / SCRIPTS))
    out = blocked(lambda: verifier._admission_resolver(root, revision))
    assert out.reason == "ADMISSION_RESOLVER_UNAVAILABLE"
    assert out.detail["module"] == "admission_errors"


def test_a_modified_working_copy_sibling_does_not_replace_the_pinned_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, revision = authority(tmp_path, FILES)
    (root / SCRIPTS / "admission_runtime.py").write_text(
        RUNTIME.replace('"c0ffee"', '"working-copy"'), encoding="utf-8"
    )
    monkeypatch.syspath_prepend(str(root / SCRIPTS))
    resolver = verifier._admission_resolver(root, revision)
    assert resolver.admission_commit(root, "main", "v") == "c0ffee"


def test_the_selector_evaluator_uses_the_same_sibling_loader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(verifier, "selector_parity_mismatches", lambda evaluator: [])
    root, revision = authority(tmp_path, FILES)
    evaluator = verifier.load_selector_evaluator(root, revision)
    assert evaluator.parse("x") == "x"
    assert evaluator.select("s", ["p"]) == ["p"]
    assert evaluator.error.__name__ == "SelectorError"
    broken = {k: v for k, v in FILES.items() if k != "legacy/selector_mirror.py"}
    other = tmp_path / "second"
    other.mkdir()
    root2, revision2 = authority(other, broken)
    out = blocked(lambda: verifier.load_selector_evaluator(root2, revision2))
    assert out.reason == "SELECTOR_EVALUATOR_UNAVAILABLE"
    assert "selector_mirror" in str(out.detail["error"])


DRIVER_MAIN = (
    MAIN
    + """

def run_driver():
    import subprocess
    import sys
    from pathlib import Path

    import admission_runtime

    here = Path(admission_runtime.__file__).resolve().parent
    done = subprocess.run(
        [sys.executable, str(here / "driver.py")], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()
"""
)
DRIVER = 'print("pinned-driver")\n'


def test_a_sibling_run_as_a_subprocess_from_file_executes_the_pinned_bytes(
    tmp_path: Path,
) -> None:
    # admission_runtime.legacy_evidence runs SKILL_SCRIPTS / "legacy_reader_driver.py", where
    # SKILL_SCRIPTS derives from __file__. That path must exist and hold the pinned bytes.
    root, revision = authority(
        tmp_path, {**FILES, "check_admission_closure.py": DRIVER_MAIN, "driver.py": DRIVER}
    )
    (root / SCRIPTS / "driver.py").write_text('print("working-copy")\n', encoding="utf-8")
    resolver = verifier._admission_resolver(root, revision)
    assert resolver.run_driver() == "pinned-driver"


def test_file_points_at_a_private_copy_of_the_pinned_tree_not_the_working_copy(
    tmp_path: Path,
) -> None:
    root, revision = authority(tmp_path, FILES)
    (root / SCRIPTS / "admission_runtime.py").write_text("tampered = True\n", encoding="utf-8")
    resolver = verifier._admission_resolver(root, revision)
    location = Path(resolver.__file__)
    assert location.is_file()
    assert root not in location.resolve().parents
    assert location.parent.joinpath("admission_runtime.py").read_text(encoding="utf-8") == RUNTIME
    assert (
        location.parent.joinpath("legacy", "selector_mirror.py").read_text(encoding="utf-8")
        == MIRROR
    )
