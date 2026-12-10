"""Lane PEC-STACK-PROOF: stack detection ignores prohibitions; docker/neo4j prove offline.

Spec: docs/campaigns/CONSTELLATION-CONT/lanes/PEC-STACK-PROOF.md.

PEC-STEP 8 "stack-proof" refused every EIE/CEG lane with "Context7 miss and no
validated official docs for docker": ``DOCKER_RE`` matched the lane's own
prohibition ("no edit to Dockerfile, compose ..."), and no committed official-docs
record existed for docker or neo4j. Detection is now clause-scoped and fails
closed, for every pattern the module detects a stack with, and the two records are
committed.
"""

from __future__ import annotations

import gzip
import importlib.util
import json
import shutil
import tempfile
import unittest
import urllib.parse
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PE_ROOT = REPO / "environment" / "program-execution"
SCRIPT = PE_ROOT / "scripts" / "context7_stack_proof.py"
RECORDS = PE_ROOT / "registry" / "stack-docs"


def _load():
    spec = importlib.util.spec_from_file_location("context7_stack_proof_prohibition", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _offline(url: str, headers=None):
    """Every network GET misses: the PEC container could not reach Context7."""
    return 401, ""


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = _load()
        self.mod.resolve_context7 = lambda: ("", "unknown")

    def names(self, text: str, field: str = "objective") -> list[str]:
        seed: dict = {"campaign_id": "c", "tasks": []}
        if field == "tasks":
            seed["tasks"] = [{"title": "t", "objective": text}]
        else:
            seed[field] = text
        return [item["name"] for item in self.mod.infer_tools(seed)]


#: (stack name the pattern infers, pattern attribute, prohibited mentions, genuine uses)
CASES = (
    (
        "docker",
        "DOCKER_RE",
        (
            "No edit to Dockerfile, compose or CI workflows.",
            "Do not touch docker-compose.yml.",
            "No Docker changes.",
            "Never modify the Dockerfile or the container image.",
            "Docker changes are out of scope.",
            "Leave the Dockerfile untouched.",
            "Run the suite without Docker.",
        ),
        (
            "Build the container image from the Dockerfile.",
            "Edit the Dockerfile to pin the base image.",
            "Run docker compose up and test the API.",
            "docker build --no-cache -t svc .",
        ),
    ),
    (
        "install",
        "INSTALL_RE",
        (
            "No pip install of new packages.",
            "Do not edit requirements.txt or package.json.",
            "package.json stays unchanged.",
        ),
        (
            # no package can be parsed: the generic tool stands (fail closed)
            "Regenerate requirements.txt from the lockfile.",
            "Run npm install in the web client.",
            "pip install -r requirements.txt",
        ),
    ),
    (
        "mcp",
        "MCP_RE",
        (
            "Do not add an MCP server.",
            "No changes to any MCP tool.",
        ),
        (
            "Expose the search as an MCP tool.",
            "Register the MCP server in the config.",
        ),
    ),
    (
        "upstream-api",
        "API_RE",
        (
            "Do not call the vendor API.",
            "No GraphQL changes.",
            "Never add a REST API.",
        ),
        (
            "Call the vendor REST API.",
            "Generate the client from the OpenAPI document.",
        ),
    ),
    (
        "upstream-api",
        "URL_RE",
        (
            "Do not call https://api.vendor.io/v1/items from the worker.",
            "Never fetch from https://hooks.slack.com/services/x.",
        ),
        (
            "POST each record to https://api.vendor.io/v1/items.",
            "See https://docs.python.org/3/library/fnmatch.html",
        ),
    ),
    (
        "semgrep",
        "EXTERNAL_PRODUCT_RE",
        (
            "Do not add Semgrep rules.",
            "No semgrep changes.",
            "Never call Semgrep here.",
        ),
        (
            "Move semgrep to the nightly lane.",
            "Semgrep runs on every pull request.",
        ),
    ),
    (
        "neo4j",
        "FRAMEWORK_PRODUCT_RE",
        (
            "Do not touch the Neo4j driver.",
            "No new Neo4j, Redis/NATS bus.",
            "No edit to the Neo4j driver or Cypher queries.",
        ),
        (
            "Use the Neo4j driver to run Cypher for the GDS job.",
            "Add a Neo4j GDS job from the domain YAML.",
        ),
    ),
)


class EveryDetectionPatternIgnoresProhibitions(_Base):
    def test_every_stack_pattern_in_the_module_is_covered(self) -> None:
        covered = {attr for _, attr, _, _ in CASES}
        module_patterns = {
            name
            for name in dir(self.mod)
            if name.endswith("_RE")
            and name
            in {
                "API_RE",
                "URL_RE",
                "MCP_RE",
                "INSTALL_RE",
                "DOCKER_RE",
                "EXTERNAL_PRODUCT_RE",
                "FRAMEWORK_PRODUCT_RE",
            }
        }
        self.assertEqual(module_patterns, covered)

    def test_a_prohibited_mention_infers_no_stack(self) -> None:
        for stack, attr, prohibited, _ in CASES:
            for text in prohibited:
                for field in ("objective", "title", "tasks"):
                    with self.subTest(pattern=attr, text=text, field=field):
                        self.assertNotIn(stack, self.names(text, field))

    def test_a_genuine_use_still_infers_the_stack(self) -> None:
        for stack, attr, _, uses in CASES:
            for text in uses:
                for field in ("objective", "tasks"):
                    with self.subTest(pattern=attr, text=text, field=field):
                        self.assertIn(stack, self.names(text, field))


class FrameworkIntentIsClauseLocal(_Base):
    def test_intent_in_a_neighbouring_clause_is_not_this_mentions_intent(self) -> None:
        self.assertNotIn("pydantic", self.names("(no new Neo4j). Factor Pydantic validation."))
        self.assertIn("pydantic", self.names("Migrate the models to Pydantic v2."))


class AmbiguityFailsClosed(_Base):
    """A mention not positively read as forbidden is use."""

    AMBIGUOUS = (
        # the prohibition ends at the sentence / semicolon / contrast
        "Do not touch the README. Build the Docker image.",
        "Do not touch the README; build the Docker image.",
        "Do not edit tests but run docker compose up.",
        "No README changes, except the Dockerfile.",
        # an action verb after the forbidden object starts a new instruction
        "Do not edit the README and build the Docker image.",
        "Do not edit the README, run the Docker image.",
        # double negatives require the stack
        "Never skip the docker build.",
        "Do not forget to rebuild the container image.",
        "Do not remove the Dockerfile.",
        # leads this module does not recognise
        "Avoid the Dockerfile where possible.",
        "No longer run Docker by hand; the runner does it.",
        # a prohibition in another field never reaches this one
        "Docker builds the image.",
    )

    def test_an_ambiguous_sentence_counts_as_use(self) -> None:
        for text in self.AMBIGUOUS:
            with self.subTest(text=text):
                self.assertIn("docker", self.names(text))

    def test_a_later_unprohibited_mention_of_a_product_is_use(self) -> None:
        self.assertIn("semgrep", self.names("Do not add Semgrep, then run semgrep in CI."))
        self.assertIn("neo4j", self.names("No README edits; upgrade the Neo4j driver."))

    def test_a_prohibition_in_one_field_does_not_reach_the_next(self) -> None:
        seed = {
            "campaign_id": "c",
            "title": "Do not touch",
            "objective": "Docker builds the image.",
            "tasks": [{"title": "Never edit", "objective": "Run the container image."}],
        }
        self.assertIn("docker", [t["name"] for t in self.mod.infer_tools(seed)])

    def test_a_flag_is_not_a_prohibition(self) -> None:
        self.assertIn("docker", self.names("docker build --no-cache ."))
        self.assertIn("httpx", self.names("pip install --no-deps httpx"))


class InstallCommandsResolveToPackages(_Base):
    """CTO directive (M2-SCHEMA): "install" is never a library name when packages are named."""

    RESOLVED = (
        (
            "npm install --save-dev --save-exact ajv@8.20.0 ajv-formats@3.0.1",
            ["ajv", "ajv-formats"],
        ),
        ("Run `npm install @types/node@22.1.0 typescript` in web/.", ["@types/node", "typescript"]),
        ("pip install httpx==0.27 'rich>=13' and pin them in requirements.txt.", ["httpx", "rich"]),
        ("pip install --index-url https://pypi.example/simple foo-bar", ["foo-bar"]),
        ("pip3 install -U 'jsonschema[format]~=4.23'", ["jsonschema"]),
        ("uv add ruff@0.6 rich", ["ruff", "rich"]),
        ("uv add --dev pytest==8.3.0", ["pytest"]),
        ("uv pip install anyio && pytest -q", ["anyio"]),
        ("brew install jq; jq . data.json", ["jq"]),
    )
    NO_PACKAGE = (
        "npm install",
        "Run npm install in the web client.",
        "pip install -r requirements.txt",
        "uv pip install -r requirements.txt -c constraints.txt",
        "pip install -e .",
        "Regenerate package.json from the lockfile.",
    )

    def test_an_install_command_names_its_packages_and_not_install(self) -> None:
        for text, packages in self.RESOLVED:
            for field in ("objective", "tasks"):
                with self.subTest(text=text, field=field):
                    names = self.names(text, field)
                    self.assertEqual([n for n in names if n != "upstream-api"], packages)
                    self.assertNotIn("install", names)

    def test_install_packages_strips_pins_and_flags(self) -> None:
        self.assertEqual(
            self.mod.install_packages(
                "npm install --save-dev --save-exact ajv@8.20.0 ajv-formats@3.0.1"
            ),
            ["ajv", "ajv-formats"],
        )

    def test_with_no_parseable_package_the_generic_tool_stands(self) -> None:
        for text in self.NO_PACKAGE:
            with self.subTest(text=text):
                self.assertEqual(self.mod.install_packages(text), [])
                self.assertIn("install", self.names(text))

    def test_a_prohibited_install_resolves_nothing(self) -> None:
        for text in ("Do not npm install ajv@8.", "Never pip install httpx."):
            with self.subTest(text=text):
                self.assertEqual(self.mod.install_packages(text), [])
                self.assertEqual(self.names(text), [])

    def test_a_package_already_detected_as_a_product_is_one_tool(self) -> None:
        names = self.names("pip install neo4j==5.28 and run the Cypher sync")
        self.assertEqual(names.count("neo4j"), 1)

    def test_m2_schema_stack_proof_never_asks_context7_for_install(self) -> None:
        self.mod.resolve_context7 = lambda: ("test-key", "test")
        asked: list[str] = []

        def context7(url: str, headers=None):
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
            if url.startswith(self.mod.CONTEXT7_SEARCH):
                name = query["libraryName"][0]
                asked.append(name)
                return 200, json.dumps({"results": [{"id": f"/org/{name}"}]})
            library = query["libraryId"][0]
            return 200, f"{library}: options must be one of the documented formats."

        primed = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, primed, True)
        seed = {
            "campaign_id": "m2-schema",
            "objective": "Validate the schema with ajv.",
            "tasks": [
                {
                    "title": "Deps",
                    "objective": "npm install --save-dev --save-exact ajv@8.20.0 ajv-formats@3.0.1",
                }
            ],
        }
        receipt = self.mod.prove_stack(seed, primed_dir=primed, fetch=context7)
        self.assertEqual(receipt["status"], "pass")
        self.assertEqual([t["name"] for t in receipt["tools"]], ["ajv", "ajv-formats"])
        self.assertEqual(asked, ["ajv", "ajv-formats"])
        self.assertNotIn("install", asked)


class CommittedDockerAndNeo4jRecords(_Base):
    HOSTS = {
        "docker": ("docs.docker.com", "/"),
        "neo4j": ("neo4j.com", "/docs/"),
    }

    def test_each_record_validates_and_comes_from_the_official_docs_over_https(self) -> None:
        for name, (host, prefix) in self.HOSTS.items():
            with self.subTest(stack=name):
                record = json.loads((RECORDS / f"{name}.json").read_text(encoding="utf-8"))
                body, errors = self.mod.validate_stack_docs_record(record, name, RECORDS)
                self.assertEqual(errors, [])
                url = urllib.parse.urlsplit(record["source_url"])
                self.assertEqual(url.scheme, "https")
                self.assertEqual(url.netloc, host)
                self.assertTrue(url.path.startswith(prefix))
                self.assertEqual(record["schema"], self.mod.STACK_DOCS_SCHEMA)
                self.assertGreater(len(body), 1000)

    def test_each_snapshot_is_what_record_stack_docs_writes(self) -> None:
        """Written by the module's record mechanism: mtime-0 gzip of the fetched bytes."""
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        for name in self.HOSTS:
            with self.subTest(stack=name):
                record = json.loads((RECORDS / f"{name}.json").read_text(encoding="utf-8"))
                committed = (RECORDS / record["snapshot"]).read_bytes()
                page = gzip.decompress(committed).decode("utf-8")
                suffix = record["snapshot"][len(name) : -len(".gz")]
                rerecorded = self.mod.record_stack_docs(
                    name,
                    record["source_url"],
                    snapshot_suffix=suffix,
                    records_dir=tmp,
                    fetch=lambda url, headers=None, page=page: (200, page),
                )
                again = json.loads(rerecorded.read_text(encoding="utf-8"))
                self.assertEqual((tmp / again["snapshot"]).read_bytes(), committed)
                for key in ("schema", "name", "source_url", "http_status", "bytes", "digest"):
                    self.assertEqual(again[key], record[key], key)

    def test_each_stack_proves_offline(self) -> None:
        for name in self.HOSTS:
            with self.subTest(stack=name):
                proven = self.mod.fetch_one_tool(
                    {"name": name, "kind": "docker" if name == "docker" else "product"},
                    {"objective": f"use {name}"},
                    fetch=_offline,
                )
                self.assertEqual(proven["source"], "validated_docs_record")
                self.assertTrue(proven["constraints"])
                self.assertTrue(proven["fetch_evidence"]["digest"].startswith("sha256:"))


class PecStepEightShapes(_Base):
    def setUp(self) -> None:
        super().setUp()
        self.primed = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.primed, True)

    def test_a_lane_forbidding_docker_passes_offline_without_docker(self) -> None:
        seed = {
            "campaign_id": "eie-lane",
            "objective": "Tighten the tenant guard in the rule engine.",
            "tasks": [
                {
                    "title": "Guard",
                    "objective": "Edit engine/guard.py only; no edit to Dockerfile, compose "
                    "or CI workflows.",
                }
            ],
        }
        receipt = self.mod.prove_stack(seed, primed_dir=self.primed, fetch=_offline)
        self.assertEqual(receipt["status"], "pass")
        self.assertNotIn("docker", [t["name"] for t in receipt["tools"]])

    def test_a_neo4j_lane_passes_stack_proof_offline(self) -> None:
        seed = {
            "campaign_id": "ceg-neo4j",
            "objective": "Use the Neo4j driver to run the Cypher sync; do not touch docker.",
            "tasks": [{"title": "Sync", "objective": "Rewrite the Cypher MERGE in graph_sync.py"}],
        }
        receipt = self.mod.prove_stack(seed, primed_dir=self.primed, fetch=_offline)
        self.assertEqual(receipt["status"], "pass")
        tools = {t["name"]: t for t in receipt["tools"]}
        self.assertEqual(set(tools), {"neo4j"})
        self.assertEqual(tools["neo4j"]["source"], "validated_docs_record")

    def test_a_docker_lane_passes_stack_proof_offline(self) -> None:
        seed = {"campaign_id": "img", "objective": "Build the container image for the worker."}
        receipt = self.mod.prove_stack(seed, primed_dir=self.primed, fetch=_offline)
        self.assertEqual(receipt["status"], "pass")
        self.assertEqual([t["name"] for t in receipt["tools"]], ["docker"])


if __name__ == "__main__":
    unittest.main()


# AUDITOR-SECTION-BEGIN (FAIL 7534659677 on #1716 @ce9af273, criterion reproduced by
# session_0144YsS4PAADzHenhW2ybtKn: the earlier auditor's commit d2832f09 is on no reachable ref)
class AuditNegatedWithoutIsUse(_Base):
    """A negation before `without`/`nor` is a double negative: the clause requires the stack."""

    def test_audit_a_negated_without_still_requires_the_stack(self) -> None:
        for text in (
            "Never deploy without Docker.",
            "No merge without a docker build.",
            "Do not release without a Docker image.",
        ):
            for field in ("objective", "tasks"):
                with self.subTest(text=text, field=field):
                    self.assertIn("docker", self.names(text, field))

    def test_audit_a_plain_without_stays_a_prohibition(self) -> None:
        for field in ("objective", "tasks"):
            with self.subTest(field=field):
                self.assertNotIn("docker", self.names("Run the suite without Docker.", field))


# AUDITOR-SECTION-END


# AUDITOR-SECTION-2-BEGIN (audit of #1764 @5ddf5f4acebdf2ecfe917bab8f4c272033654ab4, auditor
# session_0144YsS4PAADzHenhW2ybtKn). `nor` continues a prohibition; it does not negate it. At
# 16230e4b (#1716's prohibition commit) each clause below was a prohibition; the double-negative
# fix b3825af9 (now on main) reads every one as use, so a campaign that forbids the stack is
# made to prove it.
class AuditNorContinuesAProhibition(_Base):
    """A prohibition followed by `nor <other>` still prohibits the first stack."""

    def test_audit_a_prohibition_continued_by_nor_is_not_use(self) -> None:
        for text in (
            "No Docker, nor Kubernetes.",
            "No Docker nor Kubernetes.",
            "Do not use Docker, nor Helm.",
            "Do not touch the Dockerfile nor the compose file.",
            "Never build a Docker image, nor push one.",
        ):
            for field in ("objective", "tasks"):
                with self.subTest(text=text, field=field):
                    self.assertNotIn("docker", self.names(text, field))

    def test_audit_a_negated_without_after_nor_is_still_use(self) -> None:
        for field in ("objective", "tasks"):
            with self.subTest(field=field):
                self.assertIn(
                    "docker", self.names("Neither deploy nor release without Docker.", field)
                )


# AUDITOR-SECTION-2-END
