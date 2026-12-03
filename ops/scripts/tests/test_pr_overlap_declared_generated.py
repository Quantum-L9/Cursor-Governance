"""Lane GV2-03: the overlap gate honours repository-declared generated files.

A path is generated for ops/scripts/pr_overlap_check.py when it matches
GENERATED_PATH_PREFIXES or when the workspace repository's ``.gitattributes``
AT THE FETCHED BASE assigns it ``merge=l9-generated``. The attribute is never
read from HEAD or the working tree, and an unreadable attribute fails closed.

Fixtures are throwaway repos with a local bare "origin" (refs/pull/<N>/head set
in place) and a fake ``gh`` shim on PATH. Runnable as unittest or pytest.
"""

from __future__ import annotations

import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

GATE = Path(__file__).resolve().parents[1] / "pr_overlap_check.py"
SLUG = "test-o/test-n"
MANIFEST = "config/manifest.json"
DECLARATION = f"{MANIFEST} merge=l9-generated\n"
OTHER = "shared.txt"
SHARED_BASE = "line1\nline2\nline3\nline4\n"


def _load_gate():
    spec = importlib.util.spec_from_file_location("pr_overlap_check_gv203", GATE)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _env(extra_path: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = str(extra_path) + os.pathsep + env.get("PATH", "")
    env.update(
        {
            "GIT_AUTHOR_NAME": "Tester",
            "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "Tester",
            "GIT_COMMITTER_EMAIL": "t@example.com",
            "PR_OVERLAP": "block",
            "FAKE_SLUG": SLUG,
        }
    )
    env.pop("PR_STACK", None)
    env.pop("PR_OVERLAP_TELEMETRY", None)
    return env


def _run(args: list[str], cwd: Path, env: dict[str, str]) -> str:
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, env=env, check=False)
    if result.returncode != 0:
        raise AssertionError(f"command failed ({' '.join(args)}): {result.stdout}\n{result.stderr}")
    return result.stdout.strip()


def _write(repo: Path, rel: str, text: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _commit(repo: Path, env: dict[str, str], message: str) -> str:
    _run(["git", "add", "--", "."], repo, env)
    _run(["git", "commit", "-q", "-m", message], repo, env)
    return _run(["git", "rev-parse", "HEAD"], repo, env)


def _fake_gh(bindir: Path) -> None:
    gh = bindir / "gh"
    gh.write_text(
        "#!/usr/bin/env python3\nimport os, re, sys\n"
        "args = sys.argv[1:]\n"
        'if "--version" in args:\n    sys.exit(0)\n'
        'if "repo" in args:\n    print(os.environ.get("FAKE_SLUG", "")); sys.exit(0)\n'
        'if args[:1] == ["api"]:\n'
        '    joined = " ".join(args)\n'
        '    if "/compare/" in joined:\n        sys.exit(0)\n'
        '    m = re.search(r"pulls/(\\d+)/files", joined)\n'
        "    if m:\n"
        '        print(os.environ.get("FAKE_FILES_%s" % m.group(1), "")); sys.exit(0)\n'
        '    print(os.environ.get("FAKE_PULLS", "")); sys.exit(0)\n'
        "sys.exit(1)\n",
        encoding="utf-8",
    )
    gh.chmod(0o755)


def _failing_check_attr_git(bindir: Path) -> None:
    """git shim that delegates everything except ``check-attr``, which fails."""
    real = shutil.which("git")
    assert real, "git is required"
    shim = bindir / "git"
    shim.write_text(
        "#!/bin/sh\n"
        'for a in "$@"; do\n'
        '  if [ "$a" = "check-attr" ]; then\n'
        '    echo "fatal: simulated attribute read failure" >&2; exit 128\n'
        "  fi\n"
        "done\n"
        f'exec "{real}" "$@"\n',
        encoding="utf-8",
    )
    shim.chmod(0o755)


class World:
    """bare origin + work clone; main carries MANIFEST and OTHER."""

    def __init__(self, declare_on_base: bool) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="l9-gv203-"))
        self.bin = self.root / "bin"
        self.bin.mkdir()
        _fake_gh(self.bin)
        self.env = _env(self.bin)
        self.bare = self.root / "origin.git"
        subprocess.run(
            ["git", "init", "-q", "--bare", "-b", "main", str(self.bare)],
            check=True,
            capture_output=True,
        )
        self.work = self.root / "work"
        _run(["git", "clone", "-q", str(self.bare), str(self.work)], self.root, self.env)
        _write(self.work, MANIFEST, '{"version": "base"}\n')
        _write(self.work, OTHER, SHARED_BASE)
        if declare_on_base:
            _write(self.work, ".gitattributes", DECLARATION)
        _commit(self.work, self.env, "base")
        _run(["git", "push", "-q", "-u", "origin", "main"], self.work, self.env)

    def branch(self, name: str, start: str, mutate) -> str:
        _run(["git", "checkout", "-q", start], self.work, self.env)
        _run(["git", "checkout", "-q", "-b", name], self.work, self.env)
        mutate(self.work)
        sha = _commit(self.work, self.env, name)
        _run(["git", "push", "-q", "-u", "origin", name], self.work, self.env)
        return sha

    def open_pr(self, number: int, sha: str, head: str, files: list[str]) -> None:
        subprocess.run(
            ["git", "update-ref", f"refs/pull/{number}/head", sha],
            cwd=self.bare,
            env=self.env,
            check=True,
        )
        self.env["FAKE_PULLS"] = self.env.get("FAKE_PULLS", "") + f"{number}\t{head}\tmain\n"
        self.env[f"FAKE_FILES_{number}"] = "".join(f"{f}\n" for f in files)

    def advance_main(self, mutate) -> None:
        """Land a change on origin/main after our branch forked (base probe)."""
        current = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], self.work, self.env)
        _run(["git", "checkout", "-q", "main"], self.work, self.env)
        mutate(self.work)
        _commit(self.work, self.env, "main moves")
        _run(["git", "push", "-q", "origin", "main"], self.work, self.env)
        _run(["git", "checkout", "-q", current], self.work, self.env)
        _run(["git", "fetch", "-q", "origin"], self.work, self.env)

    def ours(self, mutate) -> None:
        _run(["git", "checkout", "-q", "main"], self.work, self.env)
        _run(["git", "checkout", "-q", "-b", "feat-ours"], self.work, self.env)
        mutate(self.work)
        _commit(self.work, self.env, "ours")

    def gate(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(GATE), "--workspace", str(self.work), "--base", "origin/main"],
            cwd=self.work,
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )


def _manifest(tag: str):
    return lambda w: _write(w, MANIFEST, f'{{"version": "{tag}"}}\n')


def _other(tag: str):
    return lambda w: _write(w, OTHER, SHARED_BASE.replace("line2", f"line2-{tag}"))


class DeclaredGeneratedOverlapTests(unittest.TestCase):
    # --- acceptance 1: declared at base => exempt in both probes ------------

    def test_open_pr_probe_exempts_base_declared_path(self) -> None:
        world = World(declare_on_base=True)
        sha = world.branch("feat-theirs", "main", _manifest("theirs"))
        world.open_pr(1, sha, "feat-theirs", [MANIFEST])
        world.ours(_manifest("ours"))
        result = world.gate()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("PASS", result.stdout)
        self.assertIn(f"NOTE: {MANIFEST} exempt as generated", result.stdout)
        self.assertNotIn("BLOCK", result.stdout)

    def test_base_probe_exempts_base_declared_path(self) -> None:
        world = World(declare_on_base=True)
        world.ours(_manifest("ours"))
        world.advance_main(_manifest("main-moved"))
        result = world.gate()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("conflicts with its own base", result.stdout)
        self.assertIn(f"NOTE: {MANIFEST} exempt as generated", result.stdout)

    def test_open_pr_textual_probe_exempts_declared_conflict_alongside_disjoint_overlap(
        self,
    ) -> None:
        """Both files overlap; OTHER merges cleanly, MANIFEST conflicts but is declared."""
        world = World(declare_on_base=True)

        def theirs(w: Path) -> None:
            _manifest("theirs")(w)
            _write(w, OTHER, SHARED_BASE.replace("line4", "line4-theirs"))

        def ours(w: Path) -> None:
            _manifest("ours")(w)
            _write(w, OTHER, SHARED_BASE.replace("line1", "line1-ours"))

        sha = world.branch("feat-theirs", "main", theirs)
        world.open_pr(1, sha, "feat-theirs", [MANIFEST, OTHER])
        world.ours(ours)
        result = world.gate()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("PASS", result.stdout)

    # --- acceptance 2: declared only on HEAD => still blocks ----------------

    def test_head_only_declaration_does_not_exempt_open_pr_probe(self) -> None:
        world = World(declare_on_base=False)
        sha = world.branch("feat-theirs", "main", _manifest("theirs"))
        world.open_pr(1, sha, "feat-theirs", [MANIFEST])

        def ours(w: Path) -> None:
            _manifest("ours")(w)
            _write(w, ".gitattributes", DECLARATION)

        world.ours(ours)
        result = world.gate()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("BLOCK", result.stdout)
        self.assertIn(MANIFEST, result.stdout)
        self.assertNotIn("exempt as generated", result.stdout)

    def test_head_only_declaration_does_not_exempt_base_probe(self) -> None:
        world = World(declare_on_base=False)

        def ours(w: Path) -> None:
            _manifest("ours")(w)
            _write(w, ".gitattributes", DECLARATION)

        world.ours(ours)
        world.advance_main(_manifest("main-moved"))
        result = world.gate()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("conflicts with its own base", result.stdout)
        self.assertIn(MANIFEST, result.stdout)

    def test_working_tree_declaration_does_not_exempt(self) -> None:
        """An uncommitted .gitattributes edit is never read either."""
        world = World(declare_on_base=False)
        sha = world.branch("feat-theirs", "main", _manifest("theirs"))
        world.open_pr(1, sha, "feat-theirs", [MANIFEST])
        world.ours(_manifest("ours"))
        _write(world.work, ".gitattributes", DECLARATION)
        result = world.gate()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("BLOCK", result.stdout)

    # --- acceptance 3: undeclared paths block exactly as before -------------

    def test_undeclared_conflict_blocks_open_pr_probe(self) -> None:
        world = World(declare_on_base=True)
        sha = world.branch("feat-theirs", "main", _other("theirs"))
        world.open_pr(1, sha, "feat-theirs", [OTHER])
        world.ours(_other("ours"))
        result = world.gate()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("BLOCK", result.stdout)
        self.assertIn("PR #1", result.stdout)
        self.assertIn(OTHER, result.stdout)

    def test_undeclared_conflict_blocks_base_probe(self) -> None:
        world = World(declare_on_base=True)
        world.ours(_other("ours"))
        world.advance_main(_other("main-moved"))
        result = world.gate()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("conflicts with its own base", result.stdout)
        self.assertIn(OTHER, result.stdout)

    def test_declared_and_undeclared_conflict_blocks_only_on_undeclared(self) -> None:
        world = World(declare_on_base=True)

        def theirs(w: Path) -> None:
            _manifest("theirs")(w)
            _other("theirs")(w)

        def ours(w: Path) -> None:
            _manifest("ours")(w)
            _other("ours")(w)

        sha = world.branch("feat-theirs", "main", theirs)
        world.open_pr(1, sha, "feat-theirs", [MANIFEST, OTHER])
        world.ours(ours)
        result = world.gate()
        self.assertEqual(result.returncode, 1, result.stdout)
        block = result.stdout[result.stdout.index("BLOCK") :]
        self.assertIn(f"- {OTHER}", block)
        self.assertNotIn(f"- {MANIFEST}", block)

    # --- acceptance 4: unreadable attributes fail closed and are named ------

    def test_attribute_read_failure_blocks_and_names_failure(self) -> None:
        world = World(declare_on_base=True)
        sha = world.branch("feat-theirs", "main", _manifest("theirs"))
        world.open_pr(1, sha, "feat-theirs", [MANIFEST])
        world.ours(_manifest("ours"))
        _failing_check_attr_git(world.bin)
        result = world.gate()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("BLOCK", result.stdout)
        self.assertIn("cannot read .gitattributes at base origin/main", result.stdout)
        self.assertIn("simulated attribute read failure", result.stdout)
        self.assertNotIn("exempt as generated", result.stdout)

    def test_attribute_read_failure_blocks_base_probe(self) -> None:
        world = World(declare_on_base=True)
        world.ours(_manifest("ours"))
        world.advance_main(_manifest("main-moved"))
        _failing_check_attr_git(world.bin)
        result = world.gate()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("conflicts with its own base", result.stdout)
        self.assertIn("cannot read .gitattributes at base origin/main", result.stdout)

    def test_unresolvable_base_ref_is_not_an_exemption(self) -> None:
        world = World(declare_on_base=True)
        gate = _load_gate()
        buf = io.StringIO()
        with redirect_stdout(buf):
            declared = gate.declared_generated_paths(
                world.work, "refs/heads/no-such-base", [MANIFEST]
            )
        self.assertEqual(declared, set())
        self.assertIn("cannot read .gitattributes at base refs/heads/no-such-base", buf.getvalue())

    # --- unit: the read is base-scoped and value-exact ----------------------

    def test_declared_read_uses_base_not_head(self) -> None:
        world = World(declare_on_base=False)
        world.ours(lambda w: _write(w, ".gitattributes", DECLARATION))
        gate = _load_gate()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                gate.declared_generated_paths(world.work, "origin/main", [MANIFEST]), set()
            )
            self.assertEqual(
                gate.declared_generated_paths(world.work, "HEAD", [MANIFEST]), {MANIFEST}
            )

    def test_other_merge_driver_value_is_not_generated(self) -> None:
        world = World(declare_on_base=False)
        world.advance_main(lambda w: _write(w, ".gitattributes", f"{MANIFEST} merge=union\n"))
        gate = _load_gate()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                gate.declared_generated_paths(world.work, "origin/main", [MANIFEST, OTHER]), set()
            )

    def test_glob_declaration_matches_nested_paths(self) -> None:
        world = World(declare_on_base=False)
        world.advance_main(lambda w: _write(w, ".gitattributes", "config/** merge=l9-generated\n"))
        gate = _load_gate()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                gate.declared_generated_paths(
                    world.work, "origin/main", [MANIFEST, "config/a/b.json", OTHER]
                ),
                {MANIFEST, "config/a/b.json"},
            )


# --- auditor tests (GV2-03 audit) ---
# Auditor tests for lane GV2-03 (PR #1404), judged against docs/campaigns/12-03-26/
# CG_Governance_Friction_Campaign_v2/lanes/GV2-03_OVERLAP_DECLARED_GENERATED.md.
#
# CHANGE: a path is generated when "the workspace repository's ``.gitattributes``
# at the fetched base ref assigns it ``merge=l9-generated`` (... never the
# working tree or HEAD)". ACCEPTANCE: "The same fixture with the attribute added
# only on HEAD (not on the base) still blocks."
#
# ``git check-attr --source=<base>`` reads the base tree's ``.gitattributes`` but
# ALSO ``$GIT_DIR/info/attributes``, which outranks every ``.gitattributes``.
# That file is local, untracked, not part of the base, and governance itself
# fills it: ``ops/scripts/ensure_git_merge_drivers.sh`` copies every
# ``merge=l9-generated`` line of the WORKING TREE ``.gitattributes`` into it on
# each session's wiring self-heal. A branch that adds the declaration on HEAD
# therefore has it mirrored into ``info/attributes`` and exempts its own
# conflict. These tests write ``info/attributes`` in exactly that form and
# require the gate to keep blocking.
#
# Fixtures are throwaway repos with a local bare "origin" and a fake ``gh``.
_AUDIT_BEGIN = "# BEGIN l9-versions (managed by ops/scripts/ensure_git_merge_drivers.sh)"
_AUDIT_END = "# END l9-versions"


def _audit_env(bindir: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
    env.update(
        {
            "GIT_AUTHOR_NAME": "Auditor",
            "GIT_AUTHOR_EMAIL": "a@example.com",
            "GIT_COMMITTER_NAME": "Auditor",
            "GIT_COMMITTER_EMAIL": "a@example.com",
            "PR_OVERLAP": "block",
            "FAKE_SLUG": "audit-o/audit-n",
        }
    )
    env.pop("PR_STACK", None)
    env.pop("PR_OVERLAP_TELEMETRY", None)
    return env


def _audit_git(repo: Path, env: dict[str, str], *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=repo, env=env, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {result.stderr}")
    return result.stdout.strip()


def _audit_write(repo: Path, rel: str, text: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _audit_commit(repo: Path, env: dict[str, str], message: str) -> str:
    _audit_git(repo, env, "add", "--", ".")
    _audit_git(repo, env, "commit", "-q", "-m", message)
    return _audit_git(repo, env, "rev-parse", "HEAD")


def _audit_fake_gh(bindir: Path) -> None:
    gh = bindir / "gh"
    gh.write_text(
        "#!/usr/bin/env python3\nimport os, re, sys\n"
        "args = sys.argv[1:]\n"
        'if "--version" in args:\n    sys.exit(0)\n'
        'if "repo" in args:\n    print(os.environ.get("FAKE_SLUG", "")); sys.exit(0)\n'
        'if args[:1] == ["api"]:\n'
        '    joined = " ".join(args)\n'
        '    if "/compare/" in joined:\n        sys.exit(0)\n'
        '    m = re.search(r"pulls/(\\d+)/files", joined)\n'
        "    if m:\n"
        '        print(os.environ.get("FAKE_FILES_%s" % m.group(1), "")); sys.exit(0)\n'
        '    print(os.environ.get("FAKE_PULLS", "")); sys.exit(0)\n'
        "sys.exit(1)\n",
        encoding="utf-8",
    )
    gh.chmod(0o755)


class _AuditWorld:
    """Base declares NOTHING; ours adds the declaration on HEAD only."""

    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="l9-gv203-audit-"))
        self.bin = self.root / "bin"
        self.bin.mkdir()
        _audit_fake_gh(self.bin)
        self.env = _audit_env(self.bin)
        bare = self.root / "origin.git"
        self.bare = bare
        subprocess.run(
            ["git", "init", "-q", "--bare", "-b", "main", str(bare)],
            check=True,
            capture_output=True,
        )
        self.work = self.root / "work"
        subprocess.run(
            ["git", "clone", "-q", str(bare), str(self.work)],
            check=True,
            capture_output=True,
            env=self.env,
        )
        _audit_write(self.work, MANIFEST, '{"version": "base"}\n')
        _audit_commit(self.work, self.env, "base")
        _audit_git(self.work, self.env, "push", "-q", "-u", "origin", "main")

    def manifest(self, tag: str) -> None:
        _audit_write(self.work, MANIFEST, f'{{"version": "{tag}"}}\n')

    def open_theirs(self) -> None:
        _audit_git(self.work, self.env, "checkout", "-q", "-b", "feat-theirs", "main")
        self.manifest("theirs")
        sha = _audit_commit(self.work, self.env, "theirs")
        _audit_git(self.work, self.env, "push", "-q", "-u", "origin", "feat-theirs")
        subprocess.run(["git", "update-ref", "refs/pull/1/head", sha], cwd=self.bare, check=True)
        self.env["FAKE_PULLS"] = "1\tfeat-theirs\tmain\n"
        self.env["FAKE_FILES_1"] = f"{MANIFEST}\n"

    def ours_declaring_on_head(self) -> None:
        _audit_git(self.work, self.env, "checkout", "-q", "-b", "feat-ours", "main")
        self.manifest("ours")
        _audit_write(self.work, ".gitattributes", f"{MANIFEST} merge=l9-generated\n")
        _audit_commit(self.work, self.env, "ours + head-only declaration")

    def advance_main(self) -> None:
        _audit_git(self.work, self.env, "checkout", "-q", "main")
        self.manifest("main-moved")
        _audit_commit(self.work, self.env, "main moves")
        _audit_git(self.work, self.env, "push", "-q", "origin", "main")
        _audit_git(self.work, self.env, "checkout", "-q", "feat-ours")
        _audit_git(self.work, self.env, "fetch", "-q", "origin")

    def mirror_working_tree_attributes(self) -> None:
        """What ensure_git_merge_drivers.sh writes from the working-tree .gitattributes."""
        info = Path(
            _audit_git(
                self.work,
                self.env,
                "rev-parse",
                "--path-format=absolute",
                "--git-path",
                "info/attributes",
            )
        )
        info.parent.mkdir(parents=True, exist_ok=True)
        info.write_text(
            f"{_AUDIT_BEGIN}\n**/__manifest__.py merge=l9-versions\n"
            "**/README.md merge=l9-versions\n**/tests/__init__.py merge=l9-versions\n"
            f"{MANIFEST} merge=l9-generated\n{_AUDIT_END}\n",
            encoding="utf-8",
        )

    def gate(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(GATE), "--workspace", str(self.work), "--base", "origin/main"],
            cwd=self.work,
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )


def _audit_load_gate():
    spec = importlib.util.spec_from_file_location("pr_overlap_check_gv203_audit", GATE)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class LocalInfoAttributesIsNotTheBase(unittest.TestCase):
    def test_declared_read_ignores_git_dir_info_attributes(self) -> None:
        world = _AuditWorld()
        world.ours_declaring_on_head()
        world.mirror_working_tree_attributes()
        gate = _audit_load_gate()
        with redirect_stdout(io.StringIO()):
            declared = gate.declared_generated_paths(world.work, "origin/main", [MANIFEST])
        self.assertEqual(
            declared,
            set(),
            "origin/main declares nothing; $GIT_DIR/info/attributes is not the base",
        )

    def test_open_pr_probe_blocks_when_declaration_is_head_only_and_mirrored(self) -> None:
        world = _AuditWorld()
        world.open_theirs()
        world.ours_declaring_on_head()
        world.mirror_working_tree_attributes()
        result = world.gate()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("BLOCK", result.stdout)
        self.assertNotIn("exempt as generated", result.stdout)

    def test_base_probe_blocks_when_declaration_is_head_only_and_mirrored(self) -> None:
        world = _AuditWorld()
        world.ours_declaring_on_head()
        world.advance_main()
        world.mirror_working_tree_attributes()
        result = world.gate()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("conflicts with its own base", result.stdout)
        self.assertNotIn("exempt as generated", result.stdout)


if __name__ == "__main__":
    unittest.main()
