#!/usr/bin/env python3
"""Ask the installed L9 CI Debt LSP for its state root and trust-key identity.

Run by ``defense_pack.py`` with the interpreter of the LSP's own tool
environment, so the state-root rule and the key-id derivation stay the LSP's
(``l9_debt_lsp.packs``) and are never copied here. Standard output is one JSON
object.

    defense_pack_trust.py root           {"state_root": ...}
    defense_pack_trust.py key < pub.pem  {"key_id": ..., "public_key": ...}
"""

from __future__ import annotations

import base64
import json
import sys


def main() -> int:
    if sys.argv[1:] == ["root"]:
        from l9_debt_lsp.packs.paths import default_state_root

        print(json.dumps({"state_root": str(default_state_root())}))
        return 0
    if sys.argv[1:] == ["key"]:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from l9_debt_lsp.packs.trust import public_key_id

        key = serialization.load_pem_public_key(sys.stdin.buffer.read())
        if not isinstance(key, Ed25519PublicKey):
            print("publisher key is not Ed25519", file=sys.stderr)
            return 1
        raw = base64.b64encode(key.public_bytes_raw()).decode("ascii")
        print(json.dumps({"key_id": public_key_id(raw), "public_key": raw}))
        return 0
    print("usage: defense_pack_trust.py root|key", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
