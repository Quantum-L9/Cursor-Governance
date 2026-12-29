"""topology_query: the newest published packet of each unit, verified, then asked."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
import unittest.mock
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import topology_query as tq  # noqa: E402

UNIT = "Quantum-L9/example"
SLUG = "Quantum-L9--example"
MANIFEST = b'{"files": []}'
DIGEST = f"sha256:{hashlib.sha256(MANIFEST).hexdigest()}"


def zipped(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def record(commit: str, unit: str = UNIT, digest: str = DIGEST) -> dict[str, Any]:
    return {
        "schema": tq.RECORD_SCHEMA,
        "unit": unit,
        "inputs": [{"subject": unit, "source_revision": f"git:{commit}"}],
        "topology_packet": {
            "packet_id": "packet:1",
            "bundle_manifest_digest": digest,
            "oci_ref": "ghcr.io/example@sha256:0",
        },
    }


class FakeGitHub:
    """The four answers the resolver reads, from runs given newest last."""

    def __init__(self) -> None:
        self.runs: list[dict[str, Any]] = []
        self.artifacts: dict[int, list[dict[str, Any]]] = {}
        self.blobs: dict[int, bytes] = {}
        self.read: list[str] = []

    def run(self, run_id: int, **overrides: Any) -> None:
        self.runs.append(
            {
                "id": run_id,
                "event": "workflow_run",
                "conclusion": "success",
                "created_at": f"day {run_id}",
                "head_repository": {"full_name": tq.PUBLISHER},
                **overrides,
            }
        )
        self.artifacts.setdefault(run_id, [])

    def artifact(self, run_id: int, name: str, blob: bytes, expired: bool = False) -> None:
        artifact_id = len(self.blobs) + 1
        self.blobs[artifact_id] = blob
        self.artifacts[run_id].append({"id": artifact_id, "name": name, "expired": expired})

    def publish(self, run_id: int, commit: str, *, attempt: int = 1, expired: bool = False) -> None:
        self.artifact(
            run_id,
            f"topology-publication-{run_id}-{attempt}-{SLUG}",
            zipped({"topology-publication.json": json.dumps(record(commit)).encode()}),
        )
        self.artifact(
            run_id,
            f"accepted-topology-packet-{run_id}-{attempt}-accept-{SLUG}",
            zipped({"manifest.json": MANIFEST}),
            expired,
        )

    def __call__(self, path: str) -> bytes:
        self.read.append(path)
        if "/workflows/" in path:
            return json.dumps({"workflow_runs": self.runs}).encode()
        if path.endswith("/zip"):
            return self.blobs[int(path.split("/")[-2])]
        run_id = int(path.split("/runs/")[1].split("/")[0])
        return json.dumps({"artifacts": self.artifacts[run_id]}).encode()


class TopologyQueryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.github = FakeGitHub()
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        for patch in (
            unittest.mock.patch.object(tq, "_gh", self.github),
            unittest.mock.patch.dict("os.environ", {"L9_TOPOLOGY_CACHE": cache.name}),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def test_the_newest_run_wins_whatever_order_github_lists(self) -> None:
        for run_id, commit in ((1, "a" * 40), (3, "c" * 40), (2, "b" * 40)):
            self.github.run(run_id)
            self.github.publish(run_id, commit)
        self.assertEqual(tq.resolve()[UNIT].revision, "c" * 40)

    def test_a_rerun_attempt_replaces_the_earlier_one(self) -> None:
        self.github.run(1)
        self.github.publish(1, "b" * 40, attempt=2)
        self.github.publish(1, "a" * 40, attempt=1)
        self.assertEqual(tq.resolve()[UNIT].revision, "b" * 40)

    def test_a_unit_the_newest_run_did_not_publish_keeps_its_last_packet(self) -> None:
        self.github.run(1)
        self.github.publish(1, "a" * 40)
        self.github.run(2, conclusion="failure")
        self.assertEqual(tq.resolve()[UNIT].run_id, 1)

    def test_only_the_publishers_own_production_runs_count(self) -> None:
        self.github.run(1)
        self.github.publish(1, "a" * 40)
        self.github.run(2, event="pull_request")
        self.github.publish(2, "b" * 40)
        self.github.run(3, head_repository={"full_name": "someone/fork"})
        self.github.publish(3, "c" * 40)
        self.assertEqual(tq.resolve()[UNIT].revision, "a" * 40)

    def test_a_packet_is_downloaded_once(self) -> None:
        self.github.run(1)
        self.github.publish(1, "a" * 40)
        published = tq.resolve()[UNIT]
        first = tq.fetch(published)
        self.assertEqual((first / "manifest.json").read_bytes(), MANIFEST)
        reads = len(self.github.read)
        self.assertEqual(tq.fetch(published), first)
        self.assertEqual(len(self.github.read), reads)

    def test_a_packet_that_is_not_the_recorded_one_is_refused_and_not_kept(self) -> None:
        self.github.run(1)
        self.github.publish(1, "a" * 40)
        published = tq.resolve()[UNIT]
        assert published.packet_artifact is not None
        self.github.blobs[published.packet_artifact] = zipped({"manifest.json": b"{}"})
        with self.assertRaisesRegex(tq.TopologyQueryError, "its publication"):
            tq.fetch(published)
        self.assertEqual(list(tq._bundle_dir(published).parent.iterdir()), [])

    def test_an_artifact_member_outside_its_directory_is_refused(self) -> None:
        with (
            tempfile.TemporaryDirectory() as scratch,
            self.assertRaisesRegex(tq.TopologyQueryError, "leaves its directory"),
        ):
            tq._extract(zipped({"../evil": b""}), Path(scratch))

    def test_an_expired_packet_is_reported_and_never_read_as_no_match(self) -> None:
        self.github.run(1)
        self.github.publish(1, "a" * 40, expired=True)
        output, errors = io.StringIO(), io.StringIO()
        with (
            unittest.mock.patch.object(tq, "ensure_topology", return_value=Path("/nowhere")),
            redirect_stdout(output),
            redirect_stderr(errors),
        ):
            code = tq.main(["find", "anything"])
        self.assertEqual(code, 1)
        self.assertIn("searched: nothing", output.getvalue())
        self.assertIn(f"NOT searched: {UNIT}", errors.getvalue())

    def test_no_publication_at_all_is_an_error(self) -> None:
        errors = io.StringIO()
        with redirect_stderr(errors):
            self.assertEqual(tq.main(["status"]), 2)
        self.assertIn("no live publication record", errors.getvalue())

    def test_find_ranks_a_product_definition_first_and_filters_by_kind(self) -> None:
        rows = [
            ["source.import.absolute", "pkg.retry", "none", [["src/b.py", 1]]],
            ["source.symbol.definition", "function test_retry", "none", [["tests/t.py", 9]]],
            ["source.symbol.definition", "function Retry", "none", [["src/a.py", 4]]],
            ["document.heading", "Unrelated", "none", [["docs/retry.md", 2], ["x.md", 1]]],
            ["document.heading", "Other", "none", [["docs/other.md", 2]]],
        ]
        with tempfile.TemporaryDirectory() as scratch:
            lines = Path(scratch) / "claims.jsonl"
            lines.write_text("".join(f"{json.dumps(row)}\n" for row in rows), encoding="utf-8")
            hits = tq.search(lines, "RETRY", "all")
            self.assertEqual(
                [hit[0] for hit in hits],
                ["src/a.py:4", "tests/t.py:9", "docs/retry.md:2", "src/b.py:1"],
            )
            self.assertEqual(len(tq.search(lines, "retry", "import")), 1)


class RefusedAccessTests(unittest.TestCase):
    """2026-12-29: two sessions ran `find`, got GitHub's generic 403 and attached other
    repositories; one never came back to the packets."""

    REFUSAL = (
        b"gh: GitHub access to this repository is not enabled for this session. If this session "
        b"has an add_repo tool, use it. (HTTP 403)\n"
    )

    def refused(self, path: str, stderr: bytes) -> str:
        answer = unittest.mock.Mock(returncode=1, stdout=b"", stderr=stderr)
        with (
            unittest.mock.patch.object(tq.subprocess, "run", return_value=answer),
            self.assertRaises(tq.TopologyQueryError) as caught,
        ):
            tq._gh(path)
        return str(caught.exception)

    def test_a_session_without_the_publisher_is_told_which_repository_to_attach(self) -> None:
        said = self.refused(f"repos/{tq.PUBLISHER}/actions/runs", self.REFUSAL)
        self.assertIn(f"cannot read {tq.PUBLISHER}", said)
        self.assertIn("add_repo", said)
        self.assertIn("run this command again", said)

    def test_any_other_answer_is_passed_on_as_it_came(self) -> None:
        for path, stderr in (
            (f"repos/{tq.PUBLISHER}/actions/runs", b"gh: Not Found (HTTP 404)\n"),
            ("repos/Quantum-L9/example/commits", self.REFUSAL),
        ):
            with self.subTest(path):
                said = self.refused(path, stderr)
                self.assertTrue(said.startswith(f"GitHub did not answer {path}: gh: "), said)


if __name__ == "__main__":
    unittest.main()
