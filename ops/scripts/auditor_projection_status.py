"""Report the auditor-execution projection bundle's standing (report-only).

The status reader ``governance/authority-bindings/auditor-execution.yaml`` declares. It is the
shared coding-projection classifier (``ops/scripts/coding_projection_status.py``) named with the
auditor binding, so ``/auditor`` is judged on its own bundle and profile coordinates and never
receives the coding-agent verdict. ``ops/autonomy/projection_mode.py`` runs it exactly as it runs
the coding status reader (``--format json``, optional ``--authority-root``).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ops.scripts.coding_projection_status import main as classify_main  # noqa: E402

BINDING_PATH = Path("governance/authority-bindings/auditor-execution.yaml")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--binding" in args:
        print("auditor_projection_status: --binding is fixed to " + str(BINDING_PATH))
        return 2
    return classify_main(["--binding", str(REPO_ROOT / BINDING_PATH), *args])


if __name__ == "__main__":
    raise SystemExit(main())
