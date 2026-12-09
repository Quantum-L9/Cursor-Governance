"""PEC-SPEC-PUBLISH: the ci-core-pec-2026-12 campaign sources are the ones CTO-PEC ran.

Each lane's campaign source is published byte-exact. Auditors cite these files as
``Quantum-L9/Cursor-Governance:docs/campaigns/ci-core-pec-2026-12/<LANE>/...@<sha>``,
so a byte that drifts (a formatter, a hand edit, a line-ending rewrite) would make
the cited source differ from the one that ran. This test pins every lane's sha256
and byte count as relayed by CTO-PEC, and refuses a lane directory that is not listed.
"""

from __future__ import annotations

import hashlib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "docs" / "campaigns" / "ci-core-pec-2026-12"
SOURCE_NAME = "CAMPAIGN_SOURCE.yaml"

# lane -> (sha256, bytes), as listed by CTO-PEC (session_01X2K62Gho9iFTjPiWxZt15v).
EXPECTED: dict[str, tuple[str, int]] = {
    "ENGINE-F04-1": ("0a5045672a7ce997ee5097485b43b7598a39f0b5c3dd9bdfdc137096e0912ba3", 16720),
    "ENGINE-F04-1R": ("84de2758c7dbe39e5780013710f5289349ce1eb655a36ecb6cccc101bea2adba", 14850),
    "SINK-RETIRE-Q1-B": (
        "b00d42baadd3670a65ce57b88ff922e075da0f4a1da0b11994d159db8d9927b8",
        14644,
    ),
    "CI-LAT-6-SHADOW": (
        "bde4e0e71099e24b0943b051ee93422a0163e809ec49754346515cba0a147f00",
        15904,
    ),
    "F-JUDGE-1": ("eac759959221fc87af58ac32cc09cbfb03978e958934d75c3b48ee3553bf4f1a", 15608),
    "R-457": ("4d0ca3c8e86622e5f1200c0941d76e4b0d2ab11f3dfc2d51e7f58e5b3a23abe0", 19867),
    "R-458": ("fb05d23f4176bdeb9f5b917fc59f481051104179a9c54ade064dd4f356782fff", 20755),
    "R-459": ("dd20df6752b722b13e8dd493ae06eeb3e87481e7b10d4a7d6b3cd267745996d4", 19879),
    "SDK-157": ("73c5c50767b3f1f887d0d057c9604b4888ea46663d44d35cabf9ee500ee4d6f5", 14175),
    "SDK-157B": ("fac0904f9239767d6fe8d1a1eea53b7df1844045201135c3c112227151bc477b", 16314),
    "SDK-157C": ("ef0bd524a5b5e866bbf639d4d3b22425d634ccd5f90d3e153d371f6cf46a4113", 16511),
    "SDK-156": ("840af86160b577d3202226c206db47bf9c89dd51f844f478ca576d5ab11ac4d4", 14068),
    "MEM-I8c": ("7290bac3e6c7b6a21ae8bbfb47ec3d72ae0d8a28498fd796ad0ae9eb877f7c7a", 22122),
    "MEM-I9b-R": ("44ffbb06ea6869c14d8a689204c6a43f2d9a102b6d08951c1a7530f1892dcab9", 24130),
}


class CiCorePecCampaignSourcesTest(unittest.TestCase):
    def test_the_fourteen_lanes_are_listed(self) -> None:
        self.assertEqual(len(EXPECTED), 14)

    def test_every_listed_source_is_byte_exact(self) -> None:
        for lane, (sha256, size) in EXPECTED.items():
            with self.subTest(lane=lane):
                raw = (ROOT / lane / SOURCE_NAME).read_bytes()
                self.assertEqual(len(raw), size)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), sha256)

    def test_no_unlisted_lane_or_file(self) -> None:
        lanes = {path.name for path in ROOT.iterdir() if path.is_dir()}
        self.assertEqual(lanes, set(EXPECTED))
        for lane in EXPECTED:
            with self.subTest(lane=lane):
                names = sorted(p.name for p in (ROOT / lane).iterdir())
                self.assertEqual(names, [SOURCE_NAME])


if __name__ == "__main__":
    unittest.main()
