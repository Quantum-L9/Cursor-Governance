"use strict";
const fs = require("node:fs");
const path = require("node:path");
const [distRoot, realRepo, aliasDir] = process.argv.slice(2);
const mi = require(path.join(distRoot, "dist", "metadata_index.js"));
try { fs.unlinkSync(aliasDir); } catch {}
fs.symlinkSync(realRepo, aliasDir);
for (const [label, p] of [["real", realRepo], ["alias", aliasDir]]) {
  try {
    const r = mi.readMetadataIndexBaseBytes(p);
    console.log(label, "OK exists=" + r.exists, r.sha256);
  } catch (e) {
    console.log(label, "THROW", String(e && e.message));
  }
}
