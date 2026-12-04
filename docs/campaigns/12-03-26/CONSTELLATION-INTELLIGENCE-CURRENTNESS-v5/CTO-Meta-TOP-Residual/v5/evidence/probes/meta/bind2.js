"use strict";
// usage: node bind2.js <distRoot> <repoRoot> <name> <revision> <outDir> <tree_oid> <receipt_sha256> <omitJSON>
const path = require("node:path");
const [distRoot, root, name, revision, outDir, treeOid, receiptSha, omitJson] = process.argv.slice(2);
const rm = require(path.join(distRoot, "dist", "public", "repository_model.js"));
const omit = JSON.parse(omitJson || "[]");
try {
  const packet = rm.observeRepositoryModel({
    root,
    repositoryName: name,
    sourceRevision: revision,
    producerVersion: "4.4.0",
    ...(omit.length ? { omitPatterns: omit } : {}),
    trackedCoverage: { tree_oid: treeOid, object_format: "sha1", receipt_sha256: receiptSha },
  });
  rm.emitRepositoryModelBundle(packet, { outDir });
  const cov = packet.interpretation_coverage;
  console.log(JSON.stringify({
    ok: true,
    validation: packet.validation && packet.validation.status,
    tracked_tree: cov.tracked_tree,
    artifacts: packet.payload.artifacts.map((a) => a.path || a.relative_path || a.artifact_id),
    families: cov.families.map((f) => [f.family_id, f.scope_status, f.files_claimed, f.assertion_count]),
    diags: [...new Set(packet.payload.diagnostics.map((d) => d.code))],
  }));
} catch (e) {
  console.log(JSON.stringify({ ok: false, error: String(e && e.message) }));
  process.exitCode = 1;
}
