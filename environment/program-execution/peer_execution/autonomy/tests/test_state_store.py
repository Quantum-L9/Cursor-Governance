from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

# unittest discovery (validate_autonomy.py) loads no pytest conftest: bind peer_execution here.
_PROGRAM_EXECUTION = str(Path(__file__).resolve().parents[3])
if _PROGRAM_EXECUTION not in sys.path:
    sys.path.append(_PROGRAM_EXECUTION)

from peer_execution.autonomy.models import ActionRuntime, ActionSpec, CampaignState  # noqa: E402
from peer_execution.autonomy.state_store import StateStore  # noqa: E402


class StateStoreTests(unittest.TestCase):
    def test_round_trip_and_digest_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(tmp)
            state = CampaignState(
                "campaign-1",
                "Do the work",
                {"a": ActionSpec(action_id="a", objective="A")},
                {"a": ActionRuntime()},
            )
            path = store.save(state)
            loaded = store.load("campaign-1")
            self.assertEqual(loaded.state_digest, state.state_digest)
            self.assertEqual(loaded.objective, "Do the work")

            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["objective"] = "tampered"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                store.load("campaign-1")

    def test_checkpoint_persists_next_action_set(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp))
            state = CampaignState(
                "campaign-2",
                "Checkpoint",
                {"a": ActionSpec(action_id="a", objective="A")},
                {"a": ActionRuntime()},
            )
            store.checkpoint(
                state,
                action_id="a",
                evidence={"exit_code": 0},
                next_action_set=["b", "c"],
            )
            loaded = store.load("campaign-2")
            self.assertEqual(loaded.checkpoints[0]["next_action_set"], ["b", "c"])


if __name__ == "__main__":
    unittest.main()
