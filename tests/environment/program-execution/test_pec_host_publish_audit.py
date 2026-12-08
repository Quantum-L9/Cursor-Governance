"""Auditor tests for PEC-HOST-PUBLISH (#1669): a relocated pointer stays inside its run.

The lane re-roots a container-written ``runtime/LAUNCH.json`` onto the host run
directory (``run_campaign._launch_root_map`` / ``_launch_dir``) and claims an
unresolvable path is "refused ..., never guessed"; its own test
``test_a_path_outside_the_container_root_is_refused`` names the rule. That holds
only while the outside path happens to be absent on the host. Once the pointer is
known to have been written elsewhere, a path outside the recorded root, or one that
climbs out of it with ``..``, names nothing on this machine; resolving it against the
host filesystem publishes from a directory the container chose.

These live outside ``environment/program-execution/`` so the PE ``MANIFEST.json``
digests stay the builder's; they reuse the lane's fixture by loading its module.
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LANE_TESTS = REPO / "environment" / "program-execution" / "scripts" / "tests"


def _lane_module():
    path = LANE_TESTS / "test_pec_host_publish.py"
    spec = importlib.util.spec_from_file_location("pec_host_publish_lane_tests", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


# Only the module is bound here, never its TestCase: a TestCase at module level would be
# collected here too and run the lane's tests twice.
_LANE = _lane_module()


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, PR #1669 @915883dd)
class AuditorRelocatedPointerConfinementTest(unittest.TestCase):
    setUp = _LANE.HostPublishTest.setUp
    tearDown = _LANE.HostPublishTest.tearDown
    _container_run_on_host = _LANE.HostPublishTest._container_run_on_host
    _stub_publisher = _LANE.HostPublishTest._stub_publisher
    _publish = _LANE.HostPublishTest._publish

    @classmethod
    def setUpClass(cls) -> None:
        _LANE.HostPublishTest.setUpClass.__func__(cls)

    def test_audit_an_outside_path_that_exists_on_the_host_is_still_refused(self) -> None:
        elsewhere = self.root / "host-dir-the-container-named"
        elsewhere.mkdir()
        l9 = self._container_run_on_host(blueprint=str(elsewhere))
        code, err = self._publish(l9)
        self.assertNotEqual(code, 0, "a relocated pointer's outside path was used verbatim")
        self.assertEqual(self.calls, [])
        self.assertIn("LAUNCH_PATH_UNRESOLVED", err)

    def test_audit_a_re_rooted_path_cannot_climb_out_of_the_run(self) -> None:
        escape = self.root / "escaped-blueprint"
        escape.mkdir()
        container_l9 = self.root / "pec" / "home" / ".l9"
        # Lexically under the recorded root, but ``..`` climbs out of it: re-rooted on
        # the host it lands at <root>/escaped-blueprint, outside <root>/runs/pec-run-1.
        climbing = f"{container_l9}/../../../escaped-blueprint"
        l9 = self._container_run_on_host(blueprint=climbing)
        self.assertTrue((l9 / "../../../escaped-blueprint").resolve().is_dir())
        code, err = self._publish(l9)
        self.assertNotEqual(code, 0, "a re-rooted path left the run directory")
        self.assertEqual(self.calls, [])
        self.assertIn("LAUNCH_PATH_UNRESOLVED", err)


# AUDITOR-SECTION-END


if __name__ == "__main__":
    unittest.main()
