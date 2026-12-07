"""Lane P-FMTEQ: the declared validation method ``formatter_equivalence``.

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P-FMTEQ.md. The formatter here
is a small deterministic stand-in (trailing whitespace stripped, one final
newline) reached through an injected pin resolver, so every verdict is decided
by this repository's code and not by whichever formatter a machine happens to
have. The pin manifest itself is read for real in PinManifestTests.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from typing import Any

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

from peer_execution import validation_methods as vm  # noqa: E402
from peer_execution.validation_command import (  # noqa: E402
    ValidationCommandError,
    validate_validation_command,
)

FAKE_VERSION = "1.2.3"
FORMATTER = textwrap.dedent(
    f"""\
    #!{sys.executable}
    import sys
    if "--version" in sys.argv:
        print("fakefmt {FAKE_VERSION}")
        sys.exit(0)
    if "--explode" in sys.argv:
        sys.exit(3)
    data = sys.stdin.buffer.read().decode("utf-8")
    lines = [line.rstrip() for line in data.splitlines()]
    sys.stdout.buffer.write(("\\n".join(lines).rstrip("\\n") + "\\n").encode("utf-8"))
    """
)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        _git(self.repo, "init", "-q", "-b", "main")
        _git(self.repo, "config", "user.email", "t@example.com")
        _git(self.repo, "config", "user.name", "T")
        (self.repo / "src").mkdir()
        (self.repo / "src" / "a.py").write_text("x = 1   \ny = 2\t\n\n\n", encoding="utf-8")
        (self.repo / "src" / "b.py").write_text("z = 3\n", encoding="utf-8")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", "base")
        self.base = _git(self.repo, "rev-parse", "HEAD")
        self.formatter = self.root / "fakefmt"
        self.formatter.write_text(FORMATTER, encoding="utf-8")
        self.formatter.chmod(0o755)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _pin(self, *, version: str = FAKE_VERSION, binary: Path | None = None, **kwargs: Any):
        tool = vm.PinnedTool(version=version, binary=binary or self.formatter, **kwargs)
        return lambda pin: tool if pin == "ruff" else None

    def _verify(
        self, paths=("src/a.py",), *, writable=("src/**",), resolve_pin=None, formatter="ruff"
    ) -> dict[str, Any]:
        return vm.verify_formatter_equivalence(
            repo=self.repo,
            base_sha=self.base,
            worktree=self.repo,
            formatter=formatter,
            paths=list(paths),
            writable_paths=list(writable),
            resolve_pin=resolve_pin or self._pin(),
        )

    def _format_only(self) -> None:
        (self.repo / "src" / "a.py").write_text("x = 1\ny = 2\n", encoding="utf-8")


# -- must pass -----------------------------------------------------------------


class FormatOnlyChangeTests(_Case):
    def test_a_format_only_change_passes(self) -> None:
        self._format_only()
        result = self._verify()
        self.assertEqual(result["status"], "PASS", result)
        self.assertEqual(result["code"], "FORMAT_EQUIVALENT")
        self.assertEqual(result["pinned_version"], FAKE_VERSION)
        self.assertEqual(result["base_sha"], self.base)
        self.assertEqual([item["path"] for item in result["paths"]], ["src/a.py"])

    def test_an_already_formatted_unchanged_file_passes(self) -> None:
        self.assertEqual(self._verify(paths=("src/b.py",))["status"], "PASS")

    def test_the_method_is_observational(self) -> None:
        self._format_only()
        before = _git(self.repo, "status", "--porcelain")
        head_before = (self.repo / "src" / "a.py").read_bytes()
        self._verify()
        self.assertEqual(_git(self.repo, "status", "--porcelain"), before)
        self.assertEqual((self.repo / "src" / "a.py").read_bytes(), head_before)


# -- must fail -----------------------------------------------------------------


class FailClosedTests(_Case):
    def test_a_content_change_fails(self) -> None:
        (self.repo / "src" / "a.py").write_text("x = 1\ny = 99\n", encoding="utf-8")
        result = self._verify()
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["code"], "NOT_FORMAT_EQUIVALENT")
        self.assertEqual(result["paths"][0]["code"], "NOT_FORMAT_ONLY")

    def test_one_content_change_among_format_only_changes_fails(self) -> None:
        self._format_only()
        (self.repo / "src" / "b.py").write_text("z = 4\n", encoding="utf-8")
        result = self._verify(paths=("src/a.py", "src/b.py"))
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual([item["status"] for item in result["paths"]], ["PASS", "FAIL"])

    def test_an_unpinned_formatter_fails(self) -> None:
        self._format_only()
        result = self._verify(resolve_pin=lambda pin: None)
        self.assertEqual((result["status"], result["code"]), ("FAIL", "FORMATTER_UNPINNED"))
        blank = self._verify(resolve_pin=self._pin(version=" "))
        self.assertEqual(blank["code"], "FORMATTER_UNPINNED")

    def test_a_missing_formatter_fails(self) -> None:
        self._format_only()
        for binary in (None, self.root / "absent"):
            tool = vm.PinnedTool(version=FAKE_VERSION, binary=binary)
            result = self._verify(resolve_pin=lambda pin, tool=tool: tool)
            self.assertEqual((result["status"], result["code"]), ("FAIL", "FORMATTER_UNAVAILABLE"))

    def test_a_formatter_at_another_version_fails(self) -> None:
        self._format_only()
        result = self._verify(resolve_pin=self._pin(version="9.9.9"))
        self.assertEqual((result["status"], result["code"]), ("FAIL", "FORMATTER_VERSION_MISMATCH"))
        self.assertIn("9.9.9", result["reason"])

    def test_a_path_outside_the_write_scope_fails(self) -> None:
        self._format_only()
        for paths, writable in (
            (("src/a.py",), ("docs/**",)),
            (("../outside.py",), ("**",)),
            (("/etc/passwd",), ("**",)),
            (("src/a.py", "README.md"), ("src/**",)),
        ):
            with self.subTest(paths=paths):
                result = self._verify(paths=paths, writable=writable)
                self.assertEqual(
                    (result["status"], result["code"]), ("FAIL", "PATH_OUTSIDE_WRITE_SCOPE")
                )

    def test_an_unknown_formatter_id_fails(self) -> None:
        result = self._verify(formatter="gofmt")
        self.assertEqual((result["status"], result["code"]), ("FAIL", "FORMATTER_UNKNOWN"))

    def test_a_new_or_deleted_file_is_not_a_format_only_change(self) -> None:
        (self.repo / "src" / "new.py").write_text("n = 1\n", encoding="utf-8")
        new = self._verify(paths=("src/new.py",))
        self.assertEqual(new["paths"][0]["code"], "BASE_ABSENT")
        (self.repo / "src" / "b.py").unlink()
        gone = self._verify(paths=("src/b.py",))
        self.assertEqual(gone["paths"][0]["code"], "HEAD_ABSENT")
        self.assertEqual((new["status"], gone["status"]), ("FAIL", "FAIL"))

    def test_a_formatter_that_fails_is_a_fail(self) -> None:
        self._format_only()
        broken = vm.Formatter("ruff", "ruff", ("--explode",))
        original = vm.FORMATTERS
        vm.FORMATTERS = {**original, "ruff": broken}
        try:
            result = self._verify()
        finally:
            vm.FORMATTERS = original
        self.assertEqual(result["paths"][0]["code"], "FORMATTER_FAILED")
        self.assertEqual(result["status"], "FAIL")

    def test_no_paths_is_a_fail(self) -> None:
        self.assertEqual(self._verify(paths=())["code"], "NO_PATHS")


class GitObjectBytesTests(_Case):
    """Base and head bytes come from git objects, never through a symlink (F-FMT-2)."""

    def test_a_symlinked_head_file_is_refused(self) -> None:
        outside = self.root / "outside.py"
        outside.write_text("x = 1\ny = 2\n", encoding="utf-8")
        (self.repo / "src" / "a.py").unlink()
        (self.repo / "src" / "a.py").symlink_to(outside)
        result = self._verify()
        self.assertEqual(result["paths"][0]["code"], "HEAD_ABSENT")
        self.assertEqual(result["status"], "FAIL")

    def test_a_symlink_at_the_base_is_refused(self) -> None:
        (self.repo / "src" / "link.py").symlink_to("a.py")
        _git(self.repo, "add", "src/link.py")
        _git(self.repo, "commit", "-q", "-m", "link")
        self.base = _git(self.repo, "rev-parse", "HEAD")
        result = self._verify(paths=("src/link.py",))
        self.assertEqual(result["paths"][0]["code"], "BASE_ABSENT")

    def test_the_real_index_and_refs_are_untouched(self) -> None:
        self._format_only()
        (self.repo / "src" / "b.py").write_text("z = 3   \n", encoding="utf-8")
        _git(self.repo, "add", "src/b.py")  # something staged before the run
        index = (self.repo / ".git" / "index").read_bytes()
        refs = _git(self.repo, "for-each-ref")
        head = _git(self.repo, "rev-parse", "HEAD")
        self.assertEqual(self._verify()["status"], "PASS")
        self.assertEqual((self.repo / ".git" / "index").read_bytes(), index)
        self.assertEqual(_git(self.repo, "for-each-ref"), refs)
        self.assertEqual(_git(self.repo, "rev-parse", "HEAD"), head)


class VersionTokenTests(unittest.TestCase):
    """The pin is matched as a whole version token, never a substring (F-FMT-1)."""

    def test_only_the_exact_version_matches(self) -> None:
        for output, version in (
            ("ruff 0.16.1\n", "0.16.1"),
            ("Version: 2.5.8", "2.5.8"),
            ("tool v2.5.8 (abc)", "2.5.8"),
        ):
            self.assertTrue(vm.reports_version(output, version), output)
        for output, version in (
            *((f"ruff 0.16.1{n}", "0.16.1") for n in range(10)),
            ("ruff 10.16.1", "0.16.1"),
            ("ruff 0.16.1-rc1", "0.16.1"),
            ("ruff", "0.16.1"),
            ("", "0.16.1"),
            ("ruff 0.16.1", ""),
        ):
            self.assertFalse(vm.reports_version(output, version), (output, version))


# -- the declaration and its dispatch -----------------------------------------


class DeclaredMethodTests(_Case):
    def test_a_declared_entry_runs_through_the_dispatch(self) -> None:
        self._format_only()
        entry = {
            "id": "VAL-FMT",
            "method": "formatter_equivalence",
            "formatter": "ruff",
            "paths": ["src/a.py"],
        }
        result = vm.run_declared_method(
            entry,
            repo=self.repo,
            base_sha=self.base,
            worktree=self.repo,
            writable_paths=["src/**"],
            resolve_pin=self._pin(),
        )
        self.assertEqual((result["status"], result["id"]), ("PASS", "VAL-FMT"))

    def test_a_malformed_or_unknown_entry_fails_without_running(self) -> None:
        def forbidden(_pin):  # pragma: no cover - asserted not called
            raise AssertionError("a malformed entry resolved a formatter")

        for entry, code in (
            ({"method": "formatter_equivalence", "paths": ["src/a.py"]}, "DECLARATION_INVALID"),
            (
                {"method": "formatter_equivalence", "formatter": "ruff", "paths": []},
                "DECLARATION_INVALID",
            ),
            (
                {"method": "formatter_equivalence", "formatter": "ruff", "paths": ["a", "a"]},
                "DECLARATION_INVALID",
            ),
            ({"method": "transform_equivalence", "formatter": "ruff"}, "METHOD_UNKNOWN"),
        ):
            with self.subTest(code=code):
                result = vm.run_declared_method(
                    entry,
                    repo=self.repo,
                    base_sha=self.base,
                    worktree=self.repo,
                    writable_paths=["**"],
                    resolve_pin=forbidden,
                )
                self.assertEqual((result["status"], result["code"]), ("FAIL", code))


# -- must still hold: the command-string ceiling --------------------------------


class CommandCeilingTests(unittest.TestCase):
    def test_pipes_and_inline_code_are_still_refused(self) -> None:
        for command in (
            "ruff format - < src/a.py | diff - src/a.py",
            "git show HEAD:src/a.py | ruff format - | cmp - src/a.py",
            'python3 -c "import sys"',
            "bash -c 'ruff format --diff src/a.py'",
            "ruff format --diff src/a.py && echo ok",
        ):
            with self.subTest(command=command):
                with self.assertRaises(ValidationCommandError):
                    validate_validation_command(command)


# -- the pins and the schema, read for real ------------------------------------


class PinManifestTests(unittest.TestCase):
    def test_the_pin_manifest_pins_ruff_and_biome_and_not_prettier(self) -> None:
        ruff = vm.manifest_pin("ruff")
        biome = vm.manifest_pin("biome")
        self.assertIsNotNone(ruff)
        self.assertIsNotNone(biome)
        self.assertRegex(ruff.version, r"^\d+\.\d+\.\d+$")
        self.assertRegex(biome.version, r"^\d+\.\d+\.\d+$")
        self.assertIsNone(vm.manifest_pin("prettier"))
        self.assertEqual(set(vm.FORMATTERS), {"ruff", "biome", "prettier"})


class CampaignSourceSchemaTests(unittest.TestCase):
    def setUp(self) -> None:
        import yaml

        spec = importlib.util.spec_from_file_location(
            "p_fmteq_compile", PE_ROOT / "scripts/compile_campaign_source.py"
        )
        assert spec is not None and spec.loader is not None
        self.compile = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.compile
        spec.loader.exec_module(self.compile)
        template = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
        self.document = yaml.safe_load(template.read_text(encoding="utf-8"))

    def _errors(self, entry: dict[str, Any]) -> list[str]:
        self.document["tasks"][0]["validation"] = [entry]
        return self.compile.validate_campaign_source(self.document)

    def test_a_complete_declaration_is_valid(self) -> None:
        entry = {
            "id": "VAL-FMT",
            "method": "formatter_equivalence",
            "formatter": "ruff",
            "paths": ["src/a.py"],
        }
        self.assertEqual(self._errors(entry), [])

    def test_an_incomplete_declaration_is_a_schema_error(self) -> None:
        for entry in (
            {"id": "V", "method": "formatter_equivalence", "paths": ["src/a.py"]},
            {"id": "V", "method": "formatter_equivalence", "formatter": "ruff"},
            {"id": "V", "method": "formatter_equivalence", "formatter": "ruff", "paths": []},
        ):
            with self.subTest(entry=entry):
                self.assertTrue(self._errors(entry))


if __name__ == "__main__":
    unittest.main()
