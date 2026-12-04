"use strict";
// usage: node bind.js <distRoot> <repoRoot> <name> <revision> <outDir> <tree_oid> <receipt_sha256> [interpret=true]
const path = require("node:path");
const [distRoot, root, name, revision, outDir, treeOid, receiptSha, interp] = process.argv.slice(2);
const rm = require(path.join(distRoot, "dist", "public", "repository_model.js"));
const { version } = require(path.join(distRoot, "package.json"));
const input = {
  root,
  repositoryName: name,
  sourceRevision: revision,
  producerVersion: version,
  ...(interp === "false" ? { interpret: false } : {}),
};
if (treeOid !== "-") {
  input.trackedCoverage = { tree_oid: treeOid, object_format: "sha1", receipt_sha256: receiptSha };
}
try {
  const packet = rm.observeRepositoryModel(input);
  const res = rm.emitRepositoryModelBundle(packet, { outDir });
  const cov = packet.interpretation_coverage;
  console.log(JSON.stringify({
    ok: true,
    packet_id: res.packetId,
    validation_status: packet.validation && packet.validation.status,
    tracked_tree: cov && cov.tracked_tree,
    receipt: cov && cov.tracked_coverage_receipt,
    unbound_diag: packet.payload.diagnostics.some((d) => d.code === "interpretation-coverage-unbound"),
    families: cov && cov.families.map((f) => [f.family_id, f.scope_status, f.files_claimed, f.assertion_count]),
  }));
} catch (e) {
  console.log(JSON.stringify({ ok: false, error: String(e && e.message) }));
  process.exitCode = 1;
}
