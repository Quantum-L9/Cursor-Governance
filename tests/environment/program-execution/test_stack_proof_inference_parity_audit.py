"""Auditor test for STACKPROOF-INFER (#1672): parity holds when the target names a product.

The lane spec says ``context7_stack_proof.inference_seed(document)`` "is the one
projection both stages use" and pins "inference parity between the two stages"
(``test_both_stages_infer_one_exact_name_set_for_each_source``). The stage infers
from ``campaign_input.seed_view(source)``, whose ``target`` carries the resolved
``targets[]`` identity; the bind infers from ``inference_seed(source)``, whose
``target`` is only the raw top-level ``target`` mapping (usually absent). So a
campaign whose target repository name contains a product (here ``context7``) is
inferred differently by the two stages, on an otherwise relayed source.

It lives outside ``environment/program-execution/`` so the PE ``MANIFEST.json``
digests stay the builder's; it reuses the lane's helpers by loading its module.
"""

from __future__ import annotations

import copy
import importlib.util
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LANE_TESTS = REPO / "environment" / "program-execution" / "scripts" / "tests"


def _lane_module():
    path = LANE_TESTS / "test_stack_proof_inference_parity.py"
    spec = importlib.util.spec_from_file_location("stackproof_parity_lane_tests", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_LANE = _lane_module()


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, PR #1672 @4abc84b6)
class AuditorTargetParityTest(unittest.TestCase):
    def test_audit_both_stages_infer_one_name_set_when_the_target_names_a_product(self) -> None:
        source = copy.deepcopy(_LANE._relayed_source("sdk-157"))
        repository = "Quantum-L9/context7-bridge"
        # Every alias of the one execution repository agrees, so the alias gate admits it.
        source["targets"][0]["repository_id"] = repository
        source["program"]["target_repository_id"] = repository
        source["metadata"]["intended_host"] = repository
        proof = _LANE.proof
        stage_seed = _LANE._real_seed_view(source)
        stage = {t["name"] for t in proof.infer_tools(proof.inference_seed(stage_seed))}
        bind = {t["name"] for t in proof.infer_tools(proof.inference_seed(source))}
        self.assertEqual(stage, bind)


# AUDITOR-SECTION-END


if __name__ == "__main__":
    unittest.main()
