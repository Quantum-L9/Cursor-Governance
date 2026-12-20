#!/usr/bin/env python3
"""Wrap the brief text in JSON; the digest is over the UTF-8 bytes of the "text" value."""

import hashlib
import json
import sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
text = src.read_text(encoding="utf-8")
digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
doc = {
    "schema": "l9.cu-harvest.l2.brief/v1",
    "digest_over": "UTF-8 bytes of the text field",
    "sha256": digest,
    "text": text,
}
dst.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(digest)
