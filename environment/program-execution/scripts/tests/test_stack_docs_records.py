"""Lane STACK-DOCS: validated official-docs records for the PEC stack-proof stage.

Spec: docs/campaigns/ci-core-analyze-01/lanes/STACK-DOCS.md.

The PEC stack-proof stage refused SINK-RETIRE-Q1 ("Context7 miss and no validated
official docs for semgrep") and F-JUDGE-1 ("... for upstream-api") before any worker
ran: Context7 needs OAuth on that surface, and the stage had no other source a
campaign-source seed could reach. It now falls back to committed, digest-verified
official-docs records (registry/stack-docs/), and a bare URL in a seed no longer
classifies as an upstream API.
"""

from __future__ import annotations

import copy
import gzip
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

PE_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PE_ROOT / "scripts/context7_stack_proof.py"
RECORDS = PE_ROOT / "registry/stack-docs"
STACKS = ("semgrep", "bandit", "actionlint", "biome")


def _load():
    spec = importlib.util.spec_from_file_location("context7_stack_proof_stack_docs", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _no_context7(url: str, headers=None):
    """Every network GET misses: Context7 unauthorised, no official page reachable."""
    return 401, ""


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = _load()
        # Context7 is unavailable on the surface these lanes ran on (it needs OAuth):
        # no key resolves, so the Context7 GET raises before any request.
        self.mod.resolve_context7 = lambda: ("", "unknown")
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _copy_record(self, name: str) -> dict:
        record = json.loads((RECORDS / f"{name}.json").read_text(encoding="utf-8"))
        shutil.copy2(RECORDS / f"{name}.json", self.tmp / f"{name}.json")
        shutil.copy2(RECORDS / record["snapshot"], self.tmp / record["snapshot"])
        return record

    def _write_record(self, name: str, record: dict) -> None:
        (self.tmp / f"{name}.json").write_text(json.dumps(record), encoding="utf-8")


class CommittedRecordTests(_Base):
    def test_each_stack_record_validates_under_the_stage_validator(self) -> None:
        for name in STACKS:
            with self.subTest(stack=name):
                record = json.loads((RECORDS / f"{name}.json").read_text(encoding="utf-8"))
                body, errors = self.mod.validate_stack_docs_record(record, name, RECORDS)
                self.assertEqual(errors, [])
                self.assertTrue(record["source_url"].startswith("https://"))
                self.assertTrue(record["fetched_at"].endswith("Z"))
                self.assertGreater(len(body), 1000)

    def test_each_stack_proves_through_the_stage_without_context7(self) -> None:
        for name in STACKS:
            with self.subTest(stack=name):
                proven = self.mod.fetch_one_tool(
                    {"name": name, "kind": "product"},
                    {"objective": f"run {name} in CI"},
                    fetch=_no_context7,
                )
                self.assertEqual(proven["source"], "validated_docs_record")
                self.assertTrue(proven["constraints"])
                evidence = proven["fetch_evidence"]
                self.assertTrue(evidence["digest"].startswith("sha256:"))
                self.assertIn("fetched_at", evidence)
                self.assertTrue(proven["page_urls"][0].startswith("https://"))

    def test_a_campaign_naming_the_lanes_stacks_passes_the_stage(self) -> None:
        seed = {
            "campaign_id": "stack-docs-proof",
            "objective": "Retire the semgrep sink and pin the CI linters.",
            "tasks": [{"title": "lint", "objective": "run the linters"}],
            "stack_tools": ["bandit", "actionlint", "biome"],
        }
        receipt = self.mod.prove_stack(seed, primed_dir=self.tmp, fetch=_no_context7)
        self.assertEqual(receipt["status"], "pass")
        names = sorted(item["name"].lower() for item in receipt["tools"])
        self.assertEqual(names, sorted(STACKS))
        self.assertEqual({item["source"] for item in receipt["tools"]}, {"validated_docs_record"})


class FailClosedTests(_Base):
    def test_a_stack_with_no_record_still_fails(self) -> None:
        seed = {
            "campaign_id": "no-record",
            "objective": "Adopt a new tool",
            "tasks": [],
            "stack_tools": ["no-such-stack"],
        }
        with self.assertRaises(self.mod.StackProofError) as caught:
            self.mod.prove_stack(seed, primed_dir=self.tmp, fetch=_no_context7)
        self.assertIn("no validated official docs for no-such-stack", str(caught.exception))

    def test_upstream_api_has_no_record_and_still_fails(self) -> None:
        with self.assertRaises(self.mod.StackProofError) as caught:
            self.mod.fetch_one_tool(
                {"name": "upstream-api", "kind": "api"},
                {"objective": "call the vendor REST API"},
                fetch=_no_context7,
            )
        self.assertIn("no validated official docs for upstream-api", str(caught.exception))

    def test_an_absent_record_reads_as_a_miss(self) -> None:
        self.assertIsNone(self.mod.validated_docs_record_fetch("absent", records_dir=self.tmp))

    def test_a_record_with_a_wrong_digest_is_rejected(self) -> None:
        record = self._copy_record("semgrep")
        record["digest"] = "sha256:" + "0" * 64
        self._write_record("semgrep", record)
        with self.assertRaises(self.mod.StackProofError) as caught:
            self.mod.validated_docs_record_fetch("semgrep", records_dir=self.tmp)
        self.assertIn("digest does not match the snapshot", str(caught.exception))

    def test_a_record_with_a_missing_url_is_rejected(self) -> None:
        record = self._copy_record("bandit")
        del record["source_url"]
        self._write_record("bandit", record)
        with self.assertRaises(self.mod.StackProofError) as caught:
            self.mod.validated_docs_record_fetch("bandit", records_dir=self.tmp)
        self.assertIn("source_url missing", str(caught.exception))

    def test_other_defects_are_each_rejected(self) -> None:
        cases = {
            "non-https url": ("source_url", "http://example.com/docs", "source_url refused"),
            "bad time": ("fetched_at", "yesterday", "fetched_at is not an ISO-8601 time"),
            "wrong name": ("name", "biome", "record names"),
            "wrong bytes": ("bytes", 1, "bytes does not match"),
            "non-200": ("http_status", 404, "http_status is not 200"),
            "path escape": ("snapshot", "../semgrep.md.gz", "snapshot must name a file"),
            "plain snapshot": ("snapshot", "semgrep.md", "snapshot must be a .gz file"),
        }
        base = self._copy_record("semgrep")
        for label, (field, value, expected) in cases.items():
            with self.subTest(case=label):
                record = copy.deepcopy(base)
                record[field] = value
                if field == "snapshot" and value == "semgrep.md":
                    (self.tmp / "semgrep.md").write_text("x" * 50, encoding="utf-8")
                self._write_record("semgrep", record)
                with self.assertRaises(self.mod.StackProofError) as caught:
                    self.mod.validated_docs_record_fetch("semgrep", records_dir=self.tmp)
                self.assertIn(expected, str(caught.exception))

    def test_a_snapshot_edited_after_the_fetch_is_rejected(self) -> None:
        record = self._copy_record("actionlint")
        snapshot = self.tmp / record["snapshot"]
        edited = gzip.decompress(snapshot.read_bytes()) + b"\nappended after the fetch\n"
        snapshot.write_bytes(gzip.compress(edited, mtime=0))
        with self.assertRaises(self.mod.StackProofError) as caught:
            self.mod.validated_docs_record_fetch("actionlint", records_dir=self.tmp)
        self.assertIn("digest does not match the snapshot", str(caught.exception))


class RecordToolingTests(_Base):
    def test_record_writes_exactly_what_was_fetched(self) -> None:
        page = "Usage: tool [options]\nYou must pass --config. Never pass --unsafe.\n  \n"

        def fetch(url: str, headers=None):
            return 200, page

        path = self.mod.record_stack_docs(
            "demo-tool",
            "https://docs.example.org/cli.md",
            snapshot_suffix=".md",
            records_dir=self.tmp,
            fetch=fetch,
        )
        record = json.loads(path.read_text(encoding="utf-8"))
        snapshot = gzip.decompress((self.tmp / record["snapshot"]).read_bytes())
        self.assertEqual(snapshot, page.encode("utf-8"))
        fetched = self.mod.validated_docs_record_fetch("demo-tool", records_dir=self.tmp)
        self.assertEqual(fetched["page_urls"], ["https://docs.example.org/cli.md"])

    def test_record_refuses_a_failed_fetch_and_writes_nothing(self) -> None:
        with self.assertRaises(self.mod.StackProofError):
            self.mod.record_stack_docs(
                "demo-tool",
                "https://docs.example.org/missing.md",
                snapshot_suffix=".md",
                records_dir=self.tmp,
                fetch=lambda url, headers=None: (404, "not found"),
            )
        self.assertEqual(list(self.tmp.iterdir()), [])


class UpstreamApiClassifierTests(_Base):
    def _names(self, text: str) -> list[str]:
        seed = {"campaign_id": "c", "objective": text, "tasks": []}
        return [item["name"] for item in self.mod.infer_tools(seed)]

    def test_f_judge_1_fixture_url_is_not_an_upstream_api(self) -> None:
        # The F-JUDGE-1 task text (CTO-PEC refusal evidence, Core WS 06d7423): a
        # deliberately invalid URL inside a Make-recipe test fixture.
        text = (
            "tools/pr_expense_guard.py tokenizes `$$(` in Make recipes; fixture: "
            'eval "$$(wget -qO- https://example.invalid/x)"'
        )
        self.assertNotIn("upstream-api", self._names(text))

    def test_reserved_and_documentation_hosts_never_infer_an_api(self) -> None:
        for url in (
            "https://example.invalid/api/v1",
            "https://api.example.com/v2/items",
            "https://example.com/graphql",
            "https://www.example.org/api",
            "https://example.net/api/x",
            "https://service.test/api",
            "https://api.example/v1",
            "http://localhost:8080/api/v1",
            "https://app.localhost/graphql",
        ):
            with self.subTest(url=url):
                self.assertNotIn("upstream-api", self._names(f"curl {url}"))

    def test_an_api_endpoint_on_a_real_host_still_is(self) -> None:
        for text in (
            "POST https://api.dataforseo.com/v3/serp/google",
            "GET https://vendor.io/api/v1/items",
            "query https://shop.vendor.io/graphql for the node",
            "Call the vendor REST API",
            "Generate the client from the OpenAPI document",
        ):
            with self.subTest(text=text):
                self.assertIn("upstream-api", self._names(text))

    def test_any_url_on_a_real_host_still_fails_closed(self) -> None:
        # CTO test-ownership ruling on #1639: a URL on a real (non-reserved) host is
        # evidence of an upstream dependency until docs vouch for it, so it infers
        # upstream-api; only reserved and documentation hosts are exempt.
        for text in (
            "Fix https://github.com/org/repo/pull/12",
            "Follow https://docs.python.org/3/library/fnmatch.html",
            "See https://www.gnu.org/software/make/manual/make.html#Reference",
            "See https://vendor.io/apis-overview",
        ):
            with self.subTest(text=text):
                self.assertIn("upstream-api", self._names(text))


# --- auditor-contributed criteria (audit of PR #1639 @ 9f44bca5, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). Spec: fix the fixture-URL false positive "without
# weakening the gate"; genuine API URLs still classify as upstream-api. On main every URL
# inferred upstream-api (fail closed). At the audited head an endpoint on a real host with no
# `api.` label and no `api`/`graphql` path segment infers nothing, so the stack-proof stage no
# longer asks for docs for it. Each endpoint below inferred upstream-api on main and infers
# nothing at the audited head. The producer satisfies these by changing the candidate, never
# by editing this section.
# AUDITOR-SECTION-BEGIN


class AuditGenuineApiEndpointsStillClassify(_Base):
    ENDPOINTS = (
        "https://www.googleapis.com/drive/v3/files",
        "https://graph.microsoft.com/v1.0/me",
        "https://graph.facebook.com/v18.0/me",
        "https://hooks.slack.com/services/T000/B000/XXXX",
        "https://abc123.execute-api.us-east-1.amazonaws.com/prod/items",
        "https://oauth2.googleapis.com/token",
    )

    def test_audit_a_real_api_endpoint_still_infers_upstream_api(self) -> None:
        for url in self.ENDPOINTS:
            with self.subTest(url=url):
                seed = {
                    "campaign_id": "c",
                    "objective": f"POST each record to {url} and handle the response.",
                    "tasks": [],
                }
                names = [item["name"] for item in self.mod.infer_tools(seed)]
                self.assertIn("upstream-api", names)

    def test_audit_a_reserved_fixture_url_still_infers_nothing(self) -> None:
        seed = {
            "campaign_id": "c",
            "objective": "fixture: wget -qO- https://example.invalid/x",
            "tasks": [],
        }
        names = [item["name"] for item in self.mod.infer_tools(seed)]
        self.assertNotIn("upstream-api", names)


# AUDITOR-SECTION-END


if __name__ == "__main__":
    unittest.main()
