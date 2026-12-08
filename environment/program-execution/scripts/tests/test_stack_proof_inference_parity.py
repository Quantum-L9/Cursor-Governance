"""STACKPROOF-INFER: the stack-proof stage and the compile-time bind infer one tool set.

Witnessed by CTO-PEC on governance b973fb0 (lane SDK-156, target l9-ci-sdk@342f80b):
the stack-proof stage passed, then compile failed with "stack-proof bind failed:
missing tool semgrep". Both stages call ``context7_stack_proof.infer_tools``, but over
different seeds: the stage reads the campaign's seed view (title, objective, problem,
tasks, target, stack_tools), the bind rebuilt its own (objective with a top-level
fallback, problem, tasks) without the title. ``infer_tools`` named a tool by the first
matched spelling and ``validate_receipt`` matches names exactly, so the relayed SDK-156
source (``RelayedCampaignSourceTests``) recorded "Semgrep" from its title while the bind
looked for "semgrep" from the objective's dotted ruleset token. A second, latent
divergence: negation was judged over every field joined, so a negation word ending one
field could negate the next field's first mention for one stage and not the other.

These tests run the real stage (``prove_stack``, tool evidence from a cache stub, no
network) and the real bind (``compile_campaign_source._bind_stack_proof``) on one
campaign source. ``validate_receipt`` is not weakened: a tool the bind infers and the
receipt lacks still fails.
"""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

PE_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = PE_ROOT / "scripts"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


proof = _load("stackproof_parity_proof", SCRIPTS / "context7_stack_proof.py")
compiler = _load("stackproof_parity_compile", SCRIPTS / "compile_campaign_source.py")


class ProvenCache:
    """A tool cache that already holds evidence for every tool: no network."""

    def get(self, _kind: str, _key: str) -> dict[str, Any] | None:
        return None

    def put(self, *_args: Any) -> None:
        return None


def _fetch(_url: str, _headers: dict[str, str] | None = None) -> tuple[int, str]:
    raise AssertionError("the test must not fetch")


def _stage_seed(source: dict[str, Any]) -> dict[str, Any]:
    """The stack-proof stage's seed: campaign_input.seed_view's fields, unresolved target."""

    metadata = source.get("metadata") or {}
    program = source.get("program") or {}
    return {
        "campaign_id": str(metadata.get("campaign_id") or "").strip(),
        "title": str(metadata.get("title") or program.get("name") or "").strip(),
        "objective": str(program.get("objective") or "").strip(),
        "problem_statement": str(program.get("problem_statement") or "").strip(),
        "tasks": list(source.get("tasks") or []),
        "gates": [],
        "target": dict(source.get("target") or {}),
        "stack_tools": list(source.get("stack_tools") or []),
        "plan_status": "",
    }


def _prove(seed: dict[str, Any], primed: Path) -> dict[str, Any]:
    """Run the real stage, proving each inferred tool from stub evidence."""

    def fetch_one(tool: dict[str, str], _seed: dict[str, Any], *, fetch: Any) -> dict[str, Any]:
        return {
            "name": tool["name"],
            "kind": tool["kind"],
            "constraints": [f"{tool['name']}: documented constraint"],
            "fetch_evidence": {"digest": "sha256:stub", "source": "stub"},
        }

    original = proof.fetch_one_tool
    proof.fetch_one_tool = fetch_one
    try:
        return proof.prove_stack(seed, primed_dir=primed, fetch=_fetch)
    finally:
        proof.fetch_one_tool = original


def _names(tools: list[dict[str, Any]]) -> set[str]:
    return {str(t["name"]).lower() for t in tools}


SDK_156 = {
    "schema": "campaign-source.v2",
    "metadata": {
        "campaign_id": "ci-core-pec-2026-12-sdk-156",
        "title": "SDK-156: the SDK's lint gate never blocks a pull request",
    },
    "program": {
        # The one mention sits right after the title, so the old joined-text negation
        # window read the title's "never" as negating it for the stage, not the bind.
        "objective": "Semgrep runs from the SDK's nightly lane with the pinned rule set.",
        "problem_statement": "The pull-request lane blocks on advisory lint rules.",
    },
    "tasks": [{"id": "T1", "title": "Move the lint step", "objective": "edit the workflow"}],
}

SINK_RETIRE_Q1 = {
    "schema": "campaign-source.v2",
    "metadata": {
        "campaign_id": "sink-retire-q1",
        "title": "Retire the semgrep sink from org CI",
    },
    "program": {
        "objective": "Remove the nightly semgrep sink job.",
        "problem_statement": "The semgrep sink duplicates findings already in CodeQL.",
    },
    "tasks": [{"id": "T1", "title": "Delete the semgrep sink", "objective": "remove the job"}],
}


class StackProofBindParityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.primed = Path(self.tmp.name)

    def _stage_then_bind(self, source: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        receipt = _prove(_stage_seed(source), self.primed)
        path = Path(str(receipt["path"]))
        bound = compiler._bind_stack_proof(source, path)
        return receipt, bound

    def test_sdk_156_shape_binds_when_the_stack_proof_passed(self) -> None:
        receipt, bound = self._stage_then_bind(SDK_156)
        self.assertEqual(receipt["status"], "pass")
        self.assertIn("semgrep", _names(receipt["tools"]))
        self.assertEqual(bound["status"], "pass")

    def test_both_stages_infer_the_same_tools(self) -> None:
        for source in (SDK_156, SINK_RETIRE_Q1):
            with self.subTest(campaign=source["metadata"]["campaign_id"]):
                stage = _names(proof.infer_tools(proof.inference_seed(_stage_seed(source))))
                bind = _names(proof.infer_tools(proof.inference_seed(source)))
                self.assertEqual(stage, bind)
                self.assertIn("semgrep", stage)

    def test_semgrep_named_only_in_one_field_is_inferred_by_both(self) -> None:
        for field in ("title", "objective", "problem_statement", "task"):
            source: dict[str, Any] = {
                "metadata": {"campaign_id": f"only-{field}", "title": "A lint change"},
                "program": {
                    "objective": "Change the lint lane.",
                    "problem_statement": "It is slow.",
                },
                "tasks": [{"id": "T1", "title": "Edit", "objective": "edit the workflow"}],
            }
            mention = "Run semgrep on every change"
            if field == "title":
                source["metadata"]["title"] = mention
            elif field == "task":
                source["tasks"][0]["objective"] = mention
            else:
                source["program"][field] = mention
            with self.subTest(field=field):
                receipt, bound = self._stage_then_bind(source)
                self.assertIn("semgrep", _names(receipt["tools"]))
                self.assertEqual(bound["status"], "pass")

    def test_sink_retire_q1_shape_keeps_passing(self) -> None:
        receipt, bound = self._stage_then_bind(SINK_RETIRE_Q1)
        self.assertIn("semgrep", _names(receipt["tools"]))
        self.assertEqual(bound["status"], "pass")

    def test_a_negation_in_one_field_does_not_negate_the_next(self) -> None:
        seed = {
            "campaign_id": "neg",
            "title": "This never blocks a pull request",
            "objective": "Semgrep runs nightly.",
            "tasks": [],
        }
        self.assertIn("semgrep", _names(proof.infer_tools(seed)))
        negated = dict(seed, objective="Never call Semgrep here.")
        self.assertNotIn("semgrep", _names(proof.infer_tools(negated)))

    def test_a_differently_cased_mention_names_the_same_tool(self) -> None:
        """ "Semgrep" in the title and "semgrep" in the body: the receipt records one name and
        the bind looks up that same name (receipt lookup is by exact name)."""
        source = {
            "metadata": {"campaign_id": "case", "title": "Semgrep nightly lane"},
            "program": {"objective": "Move semgrep to the nightly lane.", "problem_statement": ""},
            "tasks": [{"id": "T1", "title": "Edit", "objective": "edit the workflow"}],
        }
        receipt, bound = self._stage_then_bind(source)
        self.assertEqual([t["name"] for t in receipt["tools"]], ["semgrep"])
        self.assertEqual(bound["status"], "pass")

    def test_a_tool_missing_from_the_receipt_still_fails_the_bind(self) -> None:
        receipt, _ = self._stage_then_bind(SDK_156)
        path = Path(str(receipt["path"]))
        stripped = dict(json.loads(path.read_text(encoding="utf-8")))
        stripped["tools"] = [t for t in stripped["tools"] if t["name"].lower() != "semgrep"]
        path.write_text(json.dumps(stripped), encoding="utf-8")
        with self.assertRaisesRegex(compiler.CompileError, "missing tool"):
            compiler._bind_stack_proof(SDK_156, path)


FIXTURES = Path(__file__).resolve().parent / "fixtures" / "stackproof"
# The two sources CTO-PEC ran on governance b973fb0 against l9-ci-sdk@342f80b,
# committed byte-for-byte (sha256 as relayed).
RELAYED = {
    "sdk-156": "840af86160b577d3202226c206db47bf9c89dd51f844f478ca576d5ab11ac4d4",
    "sdk-157": "73c5c50767b3f1f887d0d057c9604b4888ea46663d44d35cabf9ee500ee4d6f5",
}


def _relayed_source(name: str) -> dict[str, Any]:
    import hashlib

    import yaml

    raw = (FIXTURES / f"{name}.CAMPAIGN_SOURCE.yaml").read_bytes()
    if hashlib.sha256(raw).hexdigest() != RELAYED[name]:
        raise AssertionError(f"{name} fixture is not the relayed source")
    return yaml.safe_load(raw.decode("utf-8"))


def _real_seed_view(source: dict[str, Any]) -> dict[str, Any]:
    """The stage's real seed: run_campaign hands prove_stack campaign_input.seed_view."""
    import sys

    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    name = "stackproof_parity_campaign_input"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, SCRIPTS / "campaign_input.py")
        if spec is None or spec.loader is None:
            raise RuntimeError("cannot load campaign_input")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name].seed_view(source)


class RelayedCampaignSourceTests(unittest.TestCase):
    """SDK-156 failed the bind after its stack proof passed; its twin SDK-157 did not.

    The divergence, pinned: SDK-156 names "Semgrep" first in ``metadata.title``. The
    stage reads the title first and recorded the tool as "Semgrep". The bind read no
    title, so its first mention was the dotted token
    ``l9_ci.rulesets.semgrep.python.l9.routing`` in ``program.objective``, which named
    "semgrep"; ``validate_receipt`` matches names exactly, so the bind reported
    "missing tool semgrep". SDK-157 never names Semgrep in its title and spells every
    mention "Semgrep", so both stages agreed.
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.primed = Path(self.tmp.name)

    def _stage_then_bind(self, source: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        receipt = _prove(_real_seed_view(source), self.primed)
        bound = compiler._bind_stack_proof(source, Path(str(receipt["path"])))
        return receipt, bound

    def test_sdk_156_binds_after_its_stack_proof_passed(self) -> None:
        receipt, bound = self._stage_then_bind(_relayed_source("sdk-156"))
        self.assertEqual(receipt["status"], "pass")
        self.assertEqual([t["name"] for t in receipt["tools"]], ["semgrep"])
        self.assertEqual(bound["status"], "pass")

    def test_sdk_157_twin_keeps_passing(self) -> None:
        receipt, bound = self._stage_then_bind(_relayed_source("sdk-157"))
        self.assertEqual(receipt["status"], "pass")
        self.assertIn("semgrep", _names(receipt["tools"]))
        self.assertEqual(bound["status"], "pass")

    def test_both_stages_infer_one_exact_name_set_for_each_source(self) -> None:
        for name in RELAYED:
            source = _relayed_source(name)
            with self.subTest(campaign=name):
                seed = _real_seed_view(source)
                stage = {t["name"] for t in proof.infer_tools(proof.inference_seed(seed))}
                bind = {t["name"] for t in proof.infer_tools(proof.inference_seed(source))}
                self.assertEqual(stage, bind)

    def test_the_diverging_field_and_token_name_one_tool(self) -> None:
        """The title's "Semgrep" and the objective's dotted ruleset token are one tool."""
        source = _relayed_source("sdk-156")
        title_only = {"campaign_id": "t", "title": source["metadata"]["title"]}
        dotted_only = {"campaign_id": "o", "objective": source["program"]["objective"]}
        self.assertIn("l9_ci.rulesets.semgrep.python.l9.routing", dotted_only["objective"])
        self.assertEqual(
            [t["name"] for t in proof.infer_tools(title_only)],
            [t["name"] for t in proof.infer_tools(dotted_only)],
        )


if __name__ == "__main__":
    unittest.main()
