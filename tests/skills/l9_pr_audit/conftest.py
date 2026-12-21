"""Keep bytecode out of the skill tree for every l9-pr-audit test.

``test_self_test.py`` runs the pack's own self-test, which refuses a skill tree holding
``__pycache__`` residue. Tests here import the pack's scripts in-process (and those scripts
import their siblings at call time) and run them as subprocesses, so with bytecode on, the
outcome of the self-test depended on which test happened to run first. CI does not set
``PYTHONDONTWRITEBYTECODE``; this sets it for the whole package instead of per file.
"""

from __future__ import annotations

import os
import sys

sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
