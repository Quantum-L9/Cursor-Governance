// repository_model.ts — Repository Model Packet (`l9.repository-model`) egress.
//
// Converts repository observations that this package already owns (inventory +
// classification evidence) into a deterministic, evidence-preserving packet that the
// l9-constellation-topology Repository Model consumer accepts without translation.
//
// Boundaries this module holds:
//   - No runtime dependency on the topology implementation, Python, or the network.
//     The wire contract is mirrored here from the bound consumer revision.
//   - Machine-specific absolute paths never participate in portable semantic identity.
//   - Capabilities and relationships are emitted only where repository evidence
//     supports them; absence stays absent and is reported as a diagnostic.
//   - Unknowns are preserved as explicit values and diagnostics, never silently
//     upgraded into certainty.

import * as crypto from "node:crypto";
import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";
import {
  observeSemanticBinding,
  SEMANTIC_BINDING_VERIFICATION_SCOPE,
  type SemanticBindingObservation,
} from "./authority";
import { TRACKED_COVERAGE_SCHEMA, TRACKED_POLICY_SCHEMA } from "./discovery_contracts";
import { defaultExtractors } from "./extractors";
import { gitWorkTreeRole, listGitIgnoredUntracked } from "./git_ignored";
import { type MaterializedGitRevision, materializeGitRevision } from "./git_tree";
import {
  DEFAULT_MAX_FILE_BYTES,
  InterpretationResult,
  interpretRepository,
  looksSecret,
} from "./interpretation";
import { InventoryRecord, InventoryResult, inventoryTree } from "./inventory";
import { compareCodePoints } from "./ordering";
import { UNKNOWN } from "./schema";

/** Re-exported so packet consumers keep one ordering import site. */
export { compareCodePoints } from "./ordering";

export const REPOSITORY_MODEL_PACKET_TYPE = "l9.repository-model";
/**
 * 1.2.0 adds the `interpretation_coverage` shell field (ADR-100): a
 * per-extractor-family scope domain bound to the tracked Git tree and the
 * external tracked-coverage receipt. It is present exactly when the
 * interpretation pass ran, so an inventory-only packet keeps its 1.1.0 identity
 * shape; the shell contract changes, so the packet version moves.
 */
export const REPOSITORY_MODEL_PACKET_VERSION = "1.2.0";
export const REPOSITORY_MODEL_PRODUCER_NAME = "l9-meta-injector.repository-model";

/** Profile identity for the observation policy this producer applies. */
const PROFILE_ID = "meta-injector-inventory-observation";
/**
 * 1.1.0 observes protected skill entrypoints: the observation walk is write-free,
 * so SKILL.md mutation protection no longer removes them from the observed set
 * (ADR-085). Which files a packet can describe changed, so the version moves.
 */
const PROFILE_VERSION = "1.1.0";
const OBSERVATION_STAGE = "meta-injector-inventory";
/** Stage recorded on diagnostics the interpretation pass raised (ADR-082). */
const INTERPRETATION_STAGE = "meta-injector-interpretation";
const RECEIPT_PACKET_TYPE = "l9.validation-receipt";
const RECEIPT_PACKET_VERSION = "1.0.0";
const RECEIPT_RELATIVE_PATH = "receipts/validation-receipt.json";
const PACKET_RELATIVE_PATH = "packet.json";
const MANIFEST_RELATIVE_PATH = "manifest.json";
const MANIFEST_VERSION = "1.0.0";
const JSON_MEDIA_TYPE = "application/json";
const SHA_PREFIX = "sha256:";
/** Schema of the interpretation-coverage domain added by ADR-100. */
const INTERPRETATION_COVERAGE_SCHEMA = "l9.interpretation-coverage/v1";

/**
 * Default emission timestamp. Mirrors the inventory default so a packet is
 * byte-deterministic unless the caller deliberately supplies a real clock value.
 * Timestamps never participate in semantic identity (the consumer strips them).
 */
const DEFAULT_GENERATED_AT = "1970-01-01T00:00:00.000Z";

// ───────────────────────────── canonical form ─────────────────────────────
// Mirrors the bound consumer's canonical_data / canonical_json / semantic_hash rules:
// object keys sorted by code point, no separator whitespace, absent fields omitted,
// and a fixed set of volatile keys removed before hashing.

/**
 * A number the contract calls a measurement rather than a count.
 *
 * This runtime has one numeric type; CPython has two, and renders them
 * differently — a score of exactly `1` is `1` here and `1.0` there. Nothing
 * about the value says which it is, so the distinction is carried explicitly
 * rather than guessed from whether the value happens to be integral. Guessing
 * would be right for `0.85` and wrong for `1`, and `1` is the value a
 * categorical signal carries when it fires.
 */
export class CanonicalFloat {
  constructor(readonly value: number) {
    if (!Number.isFinite(value)) {
      throw new TypeError(
        `repository-model: a float measurement must be finite, got ${String(value)}`,
      );
    }
  }
}

/** Mark a number as a float measurement. */
export function canonicalFloat(value: number): CanonicalFloat {
  return new CanonicalFloat(value);
}

export type CanonicalValue =
  | string
  | number
  | boolean
  | null
  | CanonicalFloat
  | CanonicalValue[]
  | { [key: string]: CanonicalValue };

const VOLATILE_KEYS: ReadonlySet<string> = new Set([
  "created_at",
  "checked_at",
  "generated_at",
  "committed_at",
  "frozen_at",
  "run_id",
  "stage_id",
  "trace_id",
  "workflow_id",
  "artifact_hash",
  "semantic_hash",
  "packet_id",
  "receipt_id",
]);

function canonicalize(value: unknown): CanonicalValue {
  if (value === null) return null;
  // Ahead of the object branch: a marker is an instance, and destructuring one
  // key by key would canonicalize it as `{"value":0.85}`.
  if (value instanceof CanonicalFloat) return value;
  if (Array.isArray(value)) return value.map((item) => canonicalize(item));
  if (typeof value === "object") {
    const source = value as Record<string, unknown>;
    const out: Record<string, CanonicalValue> = {};
    for (const key of Object.keys(source).sort(compareCodePoints)) {
      const item = source[key];
      // Absent and null are one thing here, because they are one thing on the
      // other side: the consumer canonicalizes through `model_dump(mode="json",
      // exclude_none=True)`, so a field it holds as `None` is not in the
      // document it hashes. Emitting `"root_packet_id":null` where the consumer
      // emits nothing is a different string, a different digest, and a bundle
      // rejected after every one of its byte-level hashes has verified.
      //
      // Safe because every nullable field in the consumer's models defaults to
      // `None`: an omitted field parses back to exactly the value that was
      // dropped. A nullable field without that default would already make the
      // consumer unable to read its own bundles.
      if (item === undefined || item === null) continue;
      out[key] = canonicalize(item);
    }
    return out;
  }
  if (typeof value === "number") {
    // NaN and Infinity have no JSON form and the consumer rejects both
    // (`json.dumps(..., allow_nan=False)`). Finite floats are canonical, and
    // `renderNumber` below is what makes them safe to cross the boundary.
    if (!Number.isFinite(value)) {
      throw new TypeError(
        `repository-model: only finite numbers are canonical, got ${String(value)}`,
      );
    }
    return value;
  }
  if (typeof value === "string" || typeof value === "boolean") return value;
  throw new Error(`repository-model: unsupported canonical value of type ${typeof value}`);
}

/**
 * Serialize a number exactly as the consumer's `json.dumps` would.
 *
 * The packet was integer-only, and that was not conservatism: a float's decimal
 * *formatting* differs between this runtime and CPython even when the value and
 * its shortest round-trip digits are identical. `1.0` renders as `1` here and
 * `1.0` there; `1e-7` renders as `1e-7` here and `1e-07` there. Two sides that
 * hash the same packet then compute different digests, and the consumer rejects
 * a bundle whose bytes it has already verified.
 *
 * Integer-only avoided that by making the divergence unreachable. It also made
 * the Corpus Intelligence packet unemittable, because its pair scores are
 * measurements in [0,1] — and the value a categorical signal carries when it
 * fires is exactly `1`, the worst case above.
 *
 * So the formatting is reproduced instead of avoided. CPython's `repr` (which
 * `json.dumps` uses) is: shortest digits that round-trip — which this runtime
 * already agrees on — laid out in decimal when the decimal exponent is in
 * `(-4, 16]` and in exponential form otherwise, with `.0` appended to anything
 * that would otherwise read as an integer and an exponent padded to two digits.
 * The thresholds are CPython's, not this runtime's, which is the whole point:
 * this runtime switches to exponential at different magnitudes.
 *
 * Integers are untouched, so no packet that predates this renders differently.
 * `tests/canonical_float_parity.test.ts` checks the agreement differentially
 * against a real `json.dumps`, over the boundaries and a large random sample,
 * rather than trusting this description of the rules.
 */
function renderNumber(value: number): string {
  // A plain number is a count. CPython would hold it as an `int`, which prints
  // its exact digits at every magnitude — unlike this runtime, which switches to
  // exponential notation past 1e21. `BigInt` gives those digits directly.
  if (Number.isInteger(value) && !Object.is(value, -0)) return BigInt(value).toString();
  return renderFloat(value);
}

/**
 * Render a float exactly as CPython's `json.dumps` would.
 *
 * CPython's shortest-repr layout: decimal notation when the decimal exponent is
 * in `(-4, 16]` and exponential otherwise, `.0` appended to anything that would
 * otherwise read as an integer, and an exponent padded to two digits. The
 * thresholds are CPython's, not this runtime's — this runtime stays decimal from
 * 1e-6 to 1e21, which is a wider window, and every value in the gap between the
 * two windows is a divergence.
 *
 * The digits themselves need no translation: both runtimes emit the shortest
 * decimal that round-trips the double, and agree on it.
 */
function renderFloat(value: number): string {
  const negative = value < 0 || Object.is(value, -0);
  const magnitude = Math.abs(value);
  if (magnitude === 0) return negative ? "-0.0" : "0.0";

  // `toExponential()` with no argument yields the shortest digits that uniquely
  // identify the double.
  const [mantissa, exponentText] = magnitude.toExponential().split("e");
  const digits = mantissa.replace(".", "");
  // `decpt` positions the decimal point: value = 0.<digits> x 10^decpt.
  const decpt = Number(exponentText) + 1;

  let rendered: string;
  if (decpt <= -4 || decpt > 16) {
    const exponent = decpt - 1;
    const sign = exponent < 0 ? "-" : "+";
    const padded = String(Math.abs(exponent)).padStart(2, "0");
    const fraction = digits.length > 1 ? `.${digits.slice(1)}` : "";
    rendered = `${digits[0]}${fraction}e${sign}${padded}`;
  } else if (decpt <= 0) {
    rendered = `0.${"0".repeat(-decpt)}${digits}`;
  } else if (decpt >= digits.length) {
    // Would read as an integer, so CPython appends `.0` to keep it a float.
    rendered = `${digits}${"0".repeat(decpt - digits.length)}.0`;
  } else {
    rendered = `${digits.slice(0, decpt)}.${digits.slice(decpt)}`;
  }
  return negative ? `-${rendered}` : rendered;
}

/** Render already-canonical data. Written by hand so key order can never be re-sorted by the engine. */
function render(value: CanonicalValue): string {
  if (value === null) return "null";
  if (typeof value === "boolean") return value ? "true" : "false";
  if (value instanceof CanonicalFloat) return renderFloat(value.value);
  if (typeof value === "number") return renderNumber(value);
  if (typeof value === "string") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map((item) => render(item)).join(",")}]`;
  const keys = Object.keys(value).sort(compareCodePoints);
  return `{${keys.map((key) => `${JSON.stringify(key)}:${render(value[key])}`).join(",")}}`;
}

/** Canonical JSON text for any packet-shaped value. */
export function canonicalJson(value: unknown): string {
  return render(canonicalize(value));
}

function stripVolatile(value: CanonicalValue): CanonicalValue {
  if (value instanceof CanonicalFloat) return value;
  if (Array.isArray(value)) return value.map((item) => stripVolatile(item));
  if (value !== null && typeof value === "object") {
    const out: Record<string, CanonicalValue> = {};
    for (const [key, item] of Object.entries(value)) {
      if (VOLATILE_KEYS.has(key)) continue;
      out[key] = stripVolatile(item);
    }
    return out;
  }
  return value;
}

function sha256Prefixed(content: Buffer): string {
  return SHA_PREFIX + crypto.createHash("sha256").update(content).digest("hex");
}

/** Content identity of exact text, used by interpretation evidence. */
export function sha256TextPrefixed(value: string): string {
  return sha256Prefixed(Buffer.from(value, "utf8"));
}

/** Content identity of exact bytes. */
function artifactHash(content: Buffer): string {
  return sha256Prefixed(content);
}

/** Semantic identity: volatile fields removed, then canonical bytes hashed. */
export function semanticHash(value: unknown): string {
  return sha256Prefixed(Buffer.from(render(stripVolatile(canonicalize(value))), "utf8"));
}

export function stableId(prefix: string, value: unknown): string {
  return `${prefix}:${semanticHash(value).slice(SHA_PREFIX.length)}`;
}

/**
 * Stable identity of one artifact inside a repository.
 *
 * Interpretation needs this to point an assertion at the exact file that made a
 * declaration, and the packet builder needs it to emit that file's artifact
 * record. Two implementations of the same formula would eventually disagree and
 * strand every artifact-scoped assertion, so both call this one.
 *
 * `sourcePath` is the repository-relative POSIX path, or a virtual archive
 * member locator such as `Bundle.zip!/docs/a.md`. Absolute paths never
 * participate.
 */
export function repositoryModelArtifactId(repositoryId: string, sourcePath: string): string {
  return stableId("artifact", { repository_id: repositoryId, source_path: sourcePath });
}

// ───────────────────────────── contract types ─────────────────────────────

export type RepositoryModelConfidenceLevel = "low" | "medium" | "high";
export type RepositoryModelEvidenceStrength = "none" | "weak" | "corroborated" | "direct";
export type RepositoryModelDerivationMethod =
  | "declared"
  | "deterministic"
  | "cross-record"
  | "heuristic"
  | "model-assisted"
  | "unknown";
export type RepositoryModelAuthority =
  | "source"
  | "validated-machine"
  | "derived"
  | "candidate"
  | "unknown";
export type RepositoryModelCompleteness = "partial" | "sufficient" | "complete";
export type RepositoryModelConflictStatus = "none" | "possible" | "confirmed";

export interface RepositoryModelConfidence {
  level: RepositoryModelConfidenceLevel;
  evidence_strength: RepositoryModelEvidenceStrength;
  derivation_method: RepositoryModelDerivationMethod;
  authority: RepositoryModelAuthority;
  completeness: RepositoryModelCompleteness;
  conflict_status: RepositoryModelConflictStatus;
}

export interface RepositoryModelSourceRef {
  source_path?: string;
  line_number?: number;
  content_hash?: string;
  source_revision?: string;
}

export type RepositoryModelEvidenceClass =
  | "observed"
  | "declared"
  | "derived"
  | "assisted"
  | "projected"
  | "validated"
  | "committed";
export type RepositoryModelEvidenceSourceType =
  | "file"
  | "packet"
  | "inference"
  | "validation"
  | "unknown";

export interface RepositoryModelEvidenceRecord {
  evidence_id: string;
  subject_id: string;
  field?: string;
  stage: string;
  evidence_class: RepositoryModelEvidenceClass;
  source_type: RepositoryModelEvidenceSourceType;
  source_ref: RepositoryModelSourceRef;
  value: CanonicalValue;
  confidence: RepositoryModelConfidence;
  producer: string;
  producer_version: string;
  created_at: string;
}

export interface RepositoryModelArtifactRecord {
  artifact_id: string;
  repository_id: string;
  source_path: string;
  artifact_type: string;
  family?: string;
  content_hash: string;
  body_hash?: string;
  capabilities: string[];
  dependencies: string[];
  evidence_refs: string[];
  packet_ref: string;
  confidence: RepositoryModelConfidence;
}

export interface RepositoryModelRepositoryRecord {
  repository_id: string;
  name: string;
  source_revision: string;
  packet_ref: string;
  primary_role: string;
  secondary_roles: string[];
  languages: string[];
  package_managers: string[];
  entrypoints: string[];
  workflows: string[];
  adr_refs: string[];
  governance_refs: string[];
  capability_ids: string[];
  artifact_ids: string[];
  upstream_repository_ids: string[];
  downstream_repository_ids: string[];
  unresolved_dependencies: string[];
  owner_ids: string[];
  evidence_refs: string[];
  confidence: RepositoryModelConfidence;
}

export interface RepositoryModelCapabilityRecord {
  capability_id: string;
  name: string;
  description: string;
  implemented_by: string[];
  exposed_by: string[];
  validated_by: string[];
  governed_by: string[];
  evidence_refs: string[];
  confidence: RepositoryModelConfidence;
}

export type RepositoryModelEdgeType =
  | "CONTAINS"
  | "DEPENDS_ON"
  | "IMPLEMENTS"
  | "EXPOSES"
  | "VALIDATED_BY"
  | "GOVERNED_BY"
  | "OWNED_BY"
  | "DOCUMENTED_BY"
  | "PRODUCES"
  | "CONSUMES"
  | "DERIVED_FROM"
  | "SUPERSEDES"
  | "ROUTES_TO"
  | "PUBLISHES_TO"
  | "MEMBER_OF";

export interface RepositoryModelEdgeRecord {
  edge_id: string;
  source_id: string;
  target_id: string;
  edge_type: RepositoryModelEdgeType;
  direction: "outbound" | "inbound" | "bidirectional";
  properties: Record<string, CanonicalValue>;
  evidence_refs: string[];
  confidence: RepositoryModelConfidence;
}

export interface RepositoryModelDiagnostic {
  code: string;
  severity: "info" | "warning" | "error";
  message: string;
  stage: string;
  category: string;
  subject_id?: string;
  evidence_refs?: string[];
  details?: Record<string, CanonicalValue>;
}

/**
 * A semantic claim the repository makes about itself, carried across the packet
 * boundary as first-class typed data.
 *
 * Assertions are deliberately not folded into `diagnostics`: a diagnostic
 * reports something about the observation run, while an assertion is repository
 * truth a consumer reconciles. Encoding one as the other to avoid extending the
 * contract would make semantic content unreadable without string parsing.
 *
 * Every field is required. An assertion that cannot cite an exact span in a
 * hashed source file is not emitted at all.
 */
export interface RepositoryModelAssertionRecord {
  assertion_id: string;
  subject_id: string;
  predicate: string;
  object: string;
  source_path: string;
  source_range: { start_line: number; end_line: number };
  evidence_excerpt: string;
  source_content_hash: string;
  extractor_id: string;
  evidence_class: "declared" | "observed";
  authority: RepositoryModelAuthority;
  confidence: RepositoryModelConfidenceLevel;
}

export interface RepositoryModelPayload {
  repositories: RepositoryModelRepositoryRecord[];
  artifacts: RepositoryModelArtifactRecord[];
  capabilities: RepositoryModelCapabilityRecord[];
  relationships: RepositoryModelEdgeRecord[];
  evidence: RepositoryModelEvidenceRecord[];
  diagnostics: RepositoryModelDiagnostic[];
  /** Semantic claims from the interpretation pass; empty when it did not run. */
  assertions: RepositoryModelAssertionRecord[];
}

/** Identity of the interpretation profile, present only when it ran. */
export interface RepositoryModelInterpretationProfile {
  profile_id: string;
  profile_version: string;
  profile_hash: string;
  extractor_versions: Record<string, string>;
}

/** Scope of one extractor family in the interpretation-coverage domain (ADR-100). */
export type RepositoryModelCoverageScopeStatus = "complete" | "partial" | "not_consulted";

/** Skip reasons the interpretation-coverage domain distinguishes (ADR-100). */
export interface RepositoryModelInterpretationCoverageSkipCounts {
  secret_path: number;
  over_size_limit: number;
  unsupported_encoding: number;
  not_regular_file: number;
  unreadable: number;
}

/** Per-extractor-family scope/coverage entry (ADR-100). */
export interface RepositoryModelInterpretationCoverageFamily {
  family_id: string;
  extractor_ids: string[];
  consulted: boolean;
  files_claimed: number;
  files_skipped: RepositoryModelInterpretationCoverageSkipCounts;
  assertion_count: number;
  scope_status: RepositoryModelCoverageScopeStatus;
}

/** Git-tree population the interpretation coverage is scoped against (ADR-100). */
export interface RepositoryModelTrackedTree {
  tree_oid: string;
  object_format: "sha1" | "sha256";
}

/** Reference to the external `l9.metadata-coverage/v2` receipt (ADR-081, ADR-100). */
export interface RepositoryModelTrackedCoverageReceiptReference {
  schema: "l9.metadata-coverage/v2";
  sha256: string;
}

/**
 * Interpretation coverage domain (schema `l9.interpretation-coverage/v1`).
 * Present exactly when the interpretation pass ran, so a consumer can tell a
 * consulted family that found nothing from one that was skipped or out of scope.
 * `tracked_tree` and `tracked_coverage_receipt` are present together, exactly
 * when the caller bound a tracked population (ADR-100).
 */
export interface RepositoryModelInterpretationCoverage {
  schema: "l9.interpretation-coverage/v1";
  families: RepositoryModelInterpretationCoverageFamily[];
  tracked_tree?: RepositoryModelTrackedTree;
  tracked_coverage_receipt?: RepositoryModelTrackedCoverageReceiptReference;
}

export interface RepositoryModelPacket {
  packet_type: string;
  packet_version: string;
  packet_id: string;
  subject: { repository_id: string };
  source_snapshot: { revision: string; semantic_hash: string };
  validation: { status: "passed" | "failed" | "not_run" | "blocked"; receipt_ref?: string };
  producer: { name: string; version: string };
  profile: { id: string; version: string; hash: string };
  schema_hash: string;
  semantic_hash: string;
  artifact_hash?: string;
  payload_refs: Record<string, string>;
  payload: RepositoryModelPayload;
  /** Present only when the interpretation pass ran, so it binds identity only then. */
  interpretation_profile?: RepositoryModelInterpretationProfile;
  /** Per-family scope coverage, present exactly when the interpretation pass ran (ADR-100). */
  interpretation_coverage?: RepositoryModelInterpretationCoverage;
}

export interface RepositoryModelValidationCheck {
  check_id: string;
  check_class: "schema" | "invariant" | "evidence" | "cross-reference";
  rule: string;
  status: "passed" | "failed" | "blocked" | "not_run";
  message: string;
  path?: string;
  evidence_refs: string[];
  details: Record<string, CanonicalValue>;
}

export interface RepositoryModelValidationReceipt {
  packet_type: string;
  packet_version: string;
  receipt_id: string;
  subject_packet_id: string;
  subject_semantic_hash: string;
  validator: { name: string; version: string };
  status: "passed" | "failed" | "not_run" | "blocked";
  schema_results: RepositoryModelValidationCheck[];
  invariant_results: RepositoryModelValidationCheck[];
  evidence_results: RepositoryModelValidationCheck[];
  cross_reference_results: RepositoryModelValidationCheck[];
  created_at: string;
  semantic_hash: string;
}

export interface RepositoryModelValidationResult {
  status: "passed" | "failed";
  checks: RepositoryModelValidationCheck[];
}

/** One archive observed inside a local source, expanded or held. */
export interface RepositoryModelArchiveInput {
  /** Source-relative POSIX path, or a virtual locator when the archive is nested. */
  sourcePath: string;
  /** `sha256:`-prefixed digest of the exact archive bytes, or the Unknown value. */
  contentHash: string;
  sizeBytes: number;
  nestedDepth: number;
  parentArchivePath: string | null;
  parentArchiveHash: string | null;
  expanded: boolean;
  memberCount: number;
  omittedMemberCount: number;
  /** Stable codes for the preflight or budget violations that held this archive. */
  holdCodes: string[];
}

/** One archive member, carried as a virtual artifact with exact provenance. */
export interface RepositoryModelArchiveMemberInput {
  /** Machine-independent locator, e.g. `Bundle.zip!/docs/a.md`. */
  virtualSourcePath: string;
  memberPath: string;
  contentHash: string;
  sizeBytes: number;
  parentArchivePath: string;
  parentArchiveHash: string;
  nestedDepth: number;
}

export interface RepositoryModelLocalSourceDiagnostic {
  code: string;
  severity: "info" | "warning" | "error";
  message: string;
  sourcePath?: string;
}

/**
 * Provenance overlay for a packet built from a local filesystem source.
 *
 * The artifacts themselves arrive through the inventory records, exactly as
 * repository files do. This overlay adds what inventory cannot express: which
 * artifacts are archives, which are members of which archive, and the chain that
 * links a member of a nested archive back to the outermost source file.
 */
export interface RepositoryModelLocalSourceInput {
  sourceKind: "file" | "directory" | "archive";
  /** Version of the archive resource budget that produced this observation. */
  archivePolicyVersion: string;
  archives: RepositoryModelArchiveInput[];
  members: RepositoryModelArchiveMemberInput[];
  diagnostics: RepositoryModelLocalSourceDiagnostic[];
}

export interface RepositoryModelBuildInput {
  /** Inventory observation of the repository. Produced by `inventoryTree`. */
  inventory: InventoryResult;
  /** Canonical repository name, e.g. `l9-meta-injector`. */
  repositoryName: string;
  /** Explicit source revision, e.g. `git:<40-hex>`. Never inferred. */
  sourceRevision: string;
  /** Producer version recorded in the packet and in every evidence record. */
  producerVersion: string;
  /** Emission timestamp; excluded from semantic identity. */
  generatedAt?: string;
  /**
   * Result of the deterministic interpretation pass. Optional: a packet built
   * without it carries an empty assertion domain and no interpretation profile,
   * which is exactly how packets behaved before the domain existed.
   */
  interpretation?: InterpretationResult;
  /**
   * Archive provenance for a packet built from a local filesystem source.
   * Absent for an ordinary repository observation, which keeps its prior identity.
   */
  localSource?: RepositoryModelLocalSourceInput;
  /**
   * What the observed repository's authority file establishes about its Semantic
   * Foundation binding (ADR-082). Produced by `observeSemanticBinding`; the
   * builder stays pure and never reads the file itself. Absent means the caller
   * did not observe authority, which emits nothing about it.
   */
  semanticBinding?: SemanticBindingObservation;
  /**
   * Population proof the interpretation coverage is scoped against (ADR-100):
   * the exact Git tree id plus the external `l9.metadata-coverage/v2` receipt
   * (ADR-081) the producer already computed. Both are supplied together and are
   * never derived here. Absent means no tracked population was bound: the
   * coverage domain is emitted without a tree binding and an explicit diagnostic
   * reports that gap.
   */
  trackedCoverage?: {
    tree_oid: string;
    object_format: "sha1" | "sha256";
    receipt_sha256: string;
  };
  /**
   * The verified receipt binding `observeRepositoryModel` produced (ADR-106).
   * When present it must agree exactly with `trackedCoverage`, the repository
   * name and the source revision, and the packet records it as the
   * `tracked-coverage-receipt-bound` diagnostic. A caller-asserted
   * `trackedCoverage` without it stays an unverified ADR-100 reference.
   */
  trackedCoverageReceiptBinding?: RepositoryModelTrackedCoverageReceiptBinding;
  /**
   * The bound receipt's tracked population, against which the interpretation
   * coverage is reconciled (ADR-106 part P). Present exactly when
   * `trackedCoverageReceiptBinding` is. `receiptPaths` are the receipt's tracked
   * leaf paths; `malformedPaths` are tracked JSON files the producer read from
   * the claimed revision's tree and could not parse.
   */
  trackedCoverageReconciliation?: RepositoryModelTrackedCoverageReconciliationInput;
}

/** Tracked population a receipt-bound packet's coverage is reconciled against (ADR-106 part P). */
export interface RepositoryModelTrackedCoverageReconciliationInput {
  receiptPaths: readonly string[];
  malformedPaths: readonly string[];
}

export interface RepositoryModelObservationInput {
  /** Repository root to observe. */
  root: string;
  repositoryName: string;
  sourceRevision: string;
  producerVersion: string;
  generatedAt?: string;
  /**
   * Run the deterministic interpretation pass and carry its assertions into the
   * packet. Defaults to true: observation that reads a repository and discards
   * what it declares is the behavior this seam exists to correct. Set false to
   * emit an inventory-only packet.
   */
  interpret?: boolean;
  ignore?: string[];
  omitPatterns?: string[];
  omitFile?: string;
  hashMaxBytes?: number;
  /**
   * Operator-supplied Quantum-L9/.github checkout used to verify the bound ledger
   * digests offline (ADR-082). Supplying it requests verification, and a failed
   * verification refuses to build. Nothing is fetched.
   */
  semanticsRoot?: string;
  /**
   * Authority-bound observation: refuse to build unless the repository carries a
   * structurally valid v2 binding that verifies against `semanticsRoot`.
   */
  requireSemanticBinding?: boolean;
  /**
   * Population proof the interpretation coverage is scoped against (ADR-100).
   * Passed through to the packet builder unchanged; see the same field on
   * `RepositoryModelBuildInput`.
   */
  trackedCoverage?: RepositoryModelBuildInput["trackedCoverage"];
  /**
   * Verified receipt binding (ADR-106): the raw bytes of an external
   * `l9.metadata-coverage/v2` receipt. The observation recomputes their sha256,
   * checks the receipt's schema, closure, repository and revision, and requires
   * its tree id and object format to equal the claimed revision's, read from the
   * object database. Any mismatch refuses to build; nothing is silently bound.
   * Mutually exclusive with `trackedCoverage`.
   */
  trackedCoverageReceipt?: { bytes: Uint8Array };
}

/** The facts a verified `l9.metadata-coverage/v2` receipt contributes to a binding (ADR-106). */
export interface RepositoryModelTrackedCoverageReceiptBinding {
  schema: "l9.metadata-coverage/v2";
  /** Lowercase hex sha256 of the exact receipt bytes. */
  receipt_sha256: string;
  /** The receipt's own `repository_id`, which equals the packet's repository name. */
  repository_id: string;
  /** The receipt's snapshot revision as a source revision, `git:<oid>`. */
  source_revision: string;
  tree_oid: string;
  object_format: "sha1" | "sha256";
  /**
   * Where the bound packet's tree was read (ADR-106 part W): always the claimed
   * commit's tree in the object database, never the checkout, so a modified,
   * staged, untracked or deleted file or a submodule checkout cannot reach it.
   */
  tree_observation: "object_database";
}

/** The only tree a receipt-bound packet observes (ADR-106 part W). */
const BOUND_TREE_OBSERVATION: RepositoryModelTrackedCoverageReceiptBinding["tree_observation"] =
  "object_database";

/** What a receipt alone proves, before the producer observes the tree. */
type ReceiptBindingClaim = Omit<RepositoryModelTrackedCoverageReceiptBinding, "tree_observation">;

/** One reason a receipt binding is refused; `code` is stable, `message` explains it. */
export interface RepositoryModelReceiptBindingDiagnostic {
  code: string;
  message: string;
}

/** Outcome of re-verifying a packet's receipt binding from the receipt bytes alone. */
export interface RepositoryModelReceiptBindingVerification {
  status: "verified" | "refused";
  binding?: RepositoryModelTrackedCoverageReceiptBinding;
  diagnostics: RepositoryModelReceiptBindingDiagnostic[];
}

export interface RepositoryModelEmitResult {
  bundleRoot: string;
  packetPath: string;
  receiptPath: string;
  manifestPath: string;
  packetId: string;
  semanticHash: string;
  files: { path: string; media_type: string; content_hash: string; size_bytes: number }[];
}

// ───────────────────────────── confidence ─────────────────────────────

function confidence(
  level: RepositoryModelConfidenceLevel,
  strength: RepositoryModelEvidenceStrength,
  method: RepositoryModelDerivationMethod,
  authority: RepositoryModelAuthority,
  completeness: RepositoryModelCompleteness,
): RepositoryModelConfidence {
  return {
    level,
    evidence_strength: strength,
    derivation_method: method,
    authority,
    completeness,
    conflict_status: "none",
  };
}

/**
 * Map an inventory classification score onto the consumer's decomposed confidence.
 * The thresholds are fixed so the same observation always yields the same assessment.
 * A missing content hash caps completeness at `partial` — the observation is real but
 * incomplete, and that must not be rounded up.
 */
function artifactConfidence(score: number, hashed: boolean): RepositoryModelConfidence {
  const completeness: RepositoryModelCompleteness = hashed ? "sufficient" : "partial";
  if (score >= 0.9)
    return confidence("high", "corroborated", "deterministic", "validated-machine", completeness);
  if (score >= 0.5)
    return confidence("medium", "direct", "deterministic", "validated-machine", completeness);
  return confidence("low", "weak", "heuristic", "candidate", "partial");
}

/** Facts derived deterministically from observed repository paths. */
const DERIVED_CONFIDENCE = confidence(
  "medium",
  "direct",
  "deterministic",
  "validated-machine",
  "sufficient",
);

/**
 * The repository record aggregates observed artifacts but leaves role, ownership and
 * dependency direction unresolved, so it is deliberately never better than `partial`.
 */
const REPOSITORY_CONFIDENCE = confidence(
  "medium",
  "direct",
  "deterministic",
  "validated-machine",
  "partial",
);

// ───────────────────────────── path-evidence derivation ─────────────────────────────

const LANGUAGE_BY_EXTENSION: Readonly<Record<string, string>> = {
  ".ts": "TypeScript",
  ".tsx": "TypeScript",
  ".mts": "TypeScript",
  ".cts": "TypeScript",
  ".js": "JavaScript",
  ".jsx": "JavaScript",
  ".mjs": "JavaScript",
  ".cjs": "JavaScript",
  ".py": "Python",
  ".rs": "Rust",
  ".go": "Go",
  ".rb": "Ruby",
  ".java": "Java",
  ".kt": "Kotlin",
  ".kts": "Kotlin",
  ".swift": "Swift",
  ".cs": "C#",
  ".php": "PHP",
  ".c": "C",
  ".h": "C",
  ".cc": "C++",
  ".cpp": "C++",
  ".hpp": "C++",
  ".sh": "Shell",
  ".bash": "Shell",
  ".sql": "SQL",
};

/**
 * Root-level filenames that identify a package manager by themselves. Only a file at the
 * repository root is evidence about the repository (ADR-062): a lockfile under
 * `tests/fixtures/` describes that fixture, not the repository that contains it.
 */
const PACKAGE_MANAGER_BY_FILENAME: Readonly<Record<string, string>> = {
  "package-lock.json": "npm",
  "npm-shrinkwrap.json": "npm",
  "pnpm-lock.yaml": "pnpm",
  "yarn.lock": "yarn",
  "requirements.txt": "pip",
  "poetry.lock": "poetry",
  "uv.lock": "uv",
  Pipfile: "pipenv",
  "Cargo.toml": "cargo",
  "go.mod": "go",
  Gemfile: "bundler",
  "pom.xml": "maven",
  "build.gradle": "gradle",
  "build.gradle.kts": "gradle",
  "composer.json": "composer",
};

/**
 * Manifests whose filename alone does not determine a package manager. `pyproject.toml` is
 * shared by Poetry, uv, PDM, Hatch and setuptools; the discriminator (`[tool.poetry]`,
 * `build-backend`, `[tool.uv]`) lives in the file body, which inventory observation does not
 * read. `package.json` is shared by npm, pnpm, Yarn and Bun the same way (ADR-062 extends
 * ADR-031 to it): the lockfile beside it decides. These are recorded as an explicit coverage
 * gap rather than resolved to a guess.
 */
const AMBIGUOUS_PACKAGE_MANIFESTS: ReadonlySet<string> = new Set([
  "package.json",
  "pyproject.toml",
]);

const GOVERNANCE_FILENAMES: ReadonlySet<string> = new Set([
  "CODEOWNERS",
  "AGENTS.md",
  "CLAUDE.md",
  "GOVERNANCE.md",
  "SECURITY.md",
  "CONTRIBUTING.md",
  "LICENSE",
  "INVARIANTS.md",
  "CODE_OF_CONDUCT.md",
]);

const FAMILY_BY_INVENTORY_TYPE: Readonly<Record<string, string>> = {
  code: "code",
  test: "test",
  prompt: "prompt",
  archive: "archive",
  schema: "configuration",
  config: "configuration",
  spec: "documentation",
  documentation: "documentation",
  research_markdown: "documentation",
  research_pdf: "documentation",
};

function isWorkflowPath(relativePath: string): boolean {
  return /^\.github\/workflows\/[^/]+\.(ya?ml)$/.test(relativePath);
}

/** A path directly at the repository root; an archive member (`x.zip!/y`) never is. */
function isRepositoryRootPath(relativePath: string): boolean {
  return !relativePath.includes("/");
}

/**
 * Where GitHub recognizes community-health files: the root, `.github/` and `docs/`.
 * Governance refs come only from these; a `CODEOWNERS` under `fixtures/` governs nothing
 * about this repository (ADR-062).
 */
function isGovernanceLocation(relativePath: string): boolean {
  return /^(?:\.github\/|docs\/)?[^/]+$/.test(relativePath);
}

/** Root-level ADR directories, or an `adr-*.md` at the root or in a root `adr`/`adrs`/`decisions` directory. */
function isAdrPath(relativePath: string): boolean {
  if (/^docs\/(decisions|adr|adrs)\//.test(relativePath)) return relativePath.endsWith(".md");
  return /^(?:(?:adr|adrs|decisions)\/)?adr-[^/]*\.md$/.test(relativePath);
}

function sortStrings(values: Iterable<string>): string[] {
  return [...values].sort(compareCodePoints);
}

// ───────────────────────────── interpretation coverage ─────────────────────────────
// ADR-100: per-extractor-family scope coverage, bound to the tracked tree and the
// external tracked-coverage receipt. Family membership is a rule over the
// extractor registry, not a per-run choice, so the mapping below is part of the
// coverage domain's identity (and, through `schema_hash`, the packet contract).

/** The six extractor families ADR-100 defines, each with its exact members. */
const INTERPRETATION_FAMILY_EXTRACTOR_IDS: Readonly<Record<string, readonly string[]>> = {
  "native-metadata": ["native-metadata/v1"],
  prose: ["declared-authority/v1", "repository-status/v1", "python-route-observation/v1"],
  structured: [
    "manifest/v1",
    "contract-references/v1",
    "service-spec/v1",
    "contract-invariants/v1",
    "codeowners/v1",
  ],
  "static-imports": ["static-imports/v1"],
  "workflow-structure": ["workflow-structure/v1"],
  "work-intelligence": ["document-structure/v1", "work-intelligence/v1"],
};

/** Family of an extractor id. A future id outside the recorded registry is its own family. */
function interpretationFamilyOf(extractorId: string): string {
  for (const [familyId, extractorIds] of Object.entries(INTERPRETATION_FAMILY_EXTRACTOR_IDS)) {
    if (extractorIds.includes(extractorId)) return familyId;
  }
  // The extractor id stem before `/v<N>`, so a new extractor still lands in a
  // deterministic family instead of silently dropping out of the domain.
  return extractorId.split("/")[0] ?? extractorId;
}

type InterpretationSkipReason = keyof RepositoryModelInterpretationCoverageSkipCounts;

/** The interpretation skip diagnostic codes that deny a family its input (ADR-100). */
const INTERPRETATION_SKIP_REASON_BY_DIAGNOSTIC: Readonly<Record<string, InterpretationSkipReason>> =
  {
    "interpretation.secret_path_skipped": "secret_path",
    "interpretation.file_too_large": "over_size_limit",
    "interpretation.unsupported_encoding": "unsupported_encoding",
    "interpretation.not_regular_file": "not_regular_file",
    "interpretation.unreadable": "unreadable",
  };

function emptySkipCounts(): RepositoryModelInterpretationCoverageSkipCounts {
  return {
    secret_path: 0,
    over_size_limit: 0,
    unsupported_encoding: 0,
    not_regular_file: 0,
    unreadable: 0,
  };
}

/** Diagnostic codes of the receipt-bound coverage reconciliation (ADR-106 part P). */
const COVERAGE_RECONCILED_CODE = "interpretation-coverage-reconciled";
const COVERAGE_SCOPE_EMPTY_CODE = "interpretation-coverage-scope-empty";
/** At most this many paths are listed per reason; the counts are always exact. */
const RECONCILED_PATH_LIST_LIMIT = 100;

/**
 * Manifest grammars a repository declares dependencies in that no structured
 * extractor reads (ADR-106 part P). A tracked file with one of these basenames
 * is in the structured family's scope but is never interpreted, so a bound
 * packet cannot call that family complete. The list is part of the coverage
 * contract; a grammar leaves it only when an extractor starts reading it.
 */
const UNSUPPORTED_MANIFEST_GRAMMARS: readonly string[] = [
  "Gemfile",
  "Pipfile",
  "build.gradle",
  "build.gradle.kts",
  "go.mod",
  "pom.xml",
  "setup.cfg",
  "setup.py",
];
const UNSUPPORTED_GRAMMAR_FAMILY = "structured";

/**
 * Whether an interpretation diagnostic says its extractor could not read the
 * file's structure: the extractor threw, or it reported a construct it does not
 * support (`*_unsupported`) and stopped reading that part.
 */
function isUnparsedDiagnosticCode(code: string): boolean {
  return code === "interpretation.extractor_failed" || code.endsWith("_unsupported");
}

/** Per-family tracked paths a receipt-bound coverage could not interpret. */
interface FamilyReconciliation {
  not_observed: string[];
  unparsed: string[];
  unsupported_grammar: string[];
}

function reconciledDeniedCount(reconciliation: FamilyReconciliation): number {
  return (
    reconciliation.not_observed.length +
    reconciliation.unparsed.length +
    reconciliation.unsupported_grammar.length
  );
}

function basenameOf(sourcePath: string): string {
  const slash = sourcePath.lastIndexOf("/");
  return slash < 0 ? sourcePath : sourcePath.slice(slash + 1);
}

/**
 * Build the interpretation-coverage domain for a packet that ran interpretation.
 *
 * The counts are re-derived from the same two facts the interpreter already
 * reports — the skip diagnostics it emitted and the assertions it produced —
 * plus the extractor registry's path matching. Nothing is inferred beyond what
 * the interpreter actually observed.
 */
function buildInterpretationCoverage(
  interpretation: InterpretationResult,
  fileRecords: InventoryRecord[],
  trackedCoverage: RepositoryModelBuildInput["trackedCoverage"],
  reconciliationInput?: RepositoryModelTrackedCoverageReconciliationInput,
): {
  coverage: RepositoryModelInterpretationCoverage;
  reconciliations: Map<string, FamilyReconciliation>;
  emptyFamilies: string[];
} {
  const profileExtractorIds = Object.keys(interpretation.profile.extractor_versions);
  const extractorById = new Map(defaultExtractors().map((extractor) => [extractor.id, extractor]));

  const extractorIdsByFamily = new Map<string, string[]>();
  for (const extractorId of profileExtractorIds) {
    const familyId = interpretationFamilyOf(extractorId);
    const list = extractorIdsByFamily.get(familyId) ?? [];
    list.push(extractorId);
    extractorIdsByFamily.set(familyId, list);
  }

  // Which skipped files were denied each family, by reason. A skip is a refusal
  // to open the file at all, so every family that claimed it was denied it.
  const skipReasonByPath = new Map<string, InterpretationSkipReason>();
  for (const diagnostic of interpretation.diagnostics) {
    if (diagnostic.source_path === undefined) continue;
    const reason = INTERPRETATION_SKIP_REASON_BY_DIAGNOSTIC[diagnostic.code];
    if (reason !== undefined) skipReasonByPath.set(diagnostic.source_path, reason);
  }

  const filesClaimedByFamily = new Map<string, Set<string>>();
  for (const [familyId, extractorIds] of extractorIdsByFamily) {
    const claimed = new Set<string>();
    for (const extractorId of extractorIds) {
      const extractor = extractorById.get(extractorId);
      if (extractor === undefined) continue;
      for (const record of fileRecords) {
        if (extractor.matches(record.relative_path)) claimed.add(record.relative_path);
      }
    }
    filesClaimedByFamily.set(familyId, claimed);
  }

  // ADR-106 part P: a receipt-bound coverage is reconciled against the
  // receipt's tracked leaves, not only against the files the inventory kept.
  // A claimed tracked path that was not observed, could not be parsed, or is a
  // manifest grammar nothing reads denies its family completeness.
  const reconciliations = new Map<string, FamilyReconciliation>();
  const emptyFamilies: string[] = [];
  if (reconciliationInput !== undefined) {
    const observed = new Set(fileRecords.map((record) => record.relative_path));
    const malformed = new Set(reconciliationInput.malformedPaths);
    const unparsedByFamily = new Map<string, Set<string>>();
    for (const diagnostic of interpretation.diagnostics) {
      if (
        diagnostic.source_path === undefined ||
        diagnostic.extractor_id === undefined ||
        !isUnparsedDiagnosticCode(diagnostic.code)
      ) {
        continue;
      }
      const familyId = interpretationFamilyOf(diagnostic.extractor_id);
      const set = unparsedByFamily.get(familyId) ?? new Set<string>();
      set.add(diagnostic.source_path);
      unparsedByFamily.set(familyId, set);
    }
    for (const [familyId, extractorIds] of extractorIdsByFamily) {
      const claimedTracked = new Set<string>();
      for (const extractorId of extractorIds) {
        const extractor = extractorById.get(extractorId);
        if (extractor === undefined) continue;
        for (const receiptPath of reconciliationInput.receiptPaths) {
          if (extractor.matches(receiptPath)) claimedTracked.add(receiptPath);
        }
      }
      const notObserved = [...claimedTracked].filter((p) => !observed.has(p));
      const unparsed = new Set(unparsedByFamily.get(familyId) ?? []);
      for (const p of claimedTracked) {
        // A file the interpreter refused to open is already a skip, not a parse failure.
        if (malformed.has(p) && observed.has(p) && !skipReasonByPath.has(p)) unparsed.add(p);
      }
      const unsupportedGrammar =
        familyId === UNSUPPORTED_GRAMMAR_FAMILY
          ? reconciliationInput.receiptPaths.filter((p) =>
              UNSUPPORTED_MANIFEST_GRAMMARS.includes(basenameOf(p)),
            )
          : [];
      const reconciliation: FamilyReconciliation = {
        not_observed: sortStrings(notObserved),
        unparsed: sortStrings(unparsed),
        unsupported_grammar: sortStrings(unsupportedGrammar),
      };
      if (reconciledDeniedCount(reconciliation) > 0) {
        reconciliations.set(familyId, reconciliation);
      } else if (claimedTracked.size === 0) {
        emptyFamilies.push(familyId);
      }
    }
  }

  const assertionCountByFamily = new Map<string, number>();
  for (const familyId of extractorIdsByFamily.keys()) assertionCountByFamily.set(familyId, 0);
  for (const assertion of interpretation.assertions) {
    const familyId = interpretationFamilyOf(assertion.extractor_id);
    const current = assertionCountByFamily.get(familyId);
    if (current !== undefined) assertionCountByFamily.set(familyId, current + 1);
  }

  const families: RepositoryModelInterpretationCoverageFamily[] = [];
  for (const familyId of sortStrings(extractorIdsByFamily.keys())) {
    const extractorIds = sortStrings(extractorIdsByFamily.get(familyId) ?? []);
    const claimed = filesClaimedByFamily.get(familyId) ?? new Set<string>();
    const filesSkipped = emptySkipCounts();
    let skippedTotal = 0;
    for (const path of claimed) {
      const reason = skipReasonByPath.get(path);
      if (reason === undefined) continue;
      filesSkipped[reason] += 1;
      skippedTotal += 1;
    }
    const consulted = claimed.size - skippedTotal > 0;
    const reconciled = reconciliations.get(familyId);
    const denied = reconciled === undefined ? 0 : reconciledDeniedCount(reconciled);
    const scopeStatus: RepositoryModelCoverageScopeStatus = !consulted
      ? "not_consulted"
      : skippedTotal > 0 || denied > 0
        ? "partial"
        : "complete";
    families.push({
      family_id: familyId,
      extractor_ids: extractorIds,
      consulted,
      files_claimed: claimed.size,
      files_skipped: filesSkipped,
      assertion_count: assertionCountByFamily.get(familyId) ?? 0,
      scope_status: scopeStatus,
    });
  }

  const coverage: RepositoryModelInterpretationCoverage = {
    schema: INTERPRETATION_COVERAGE_SCHEMA,
    families,
  };
  if (trackedCoverage !== undefined) {
    coverage.tracked_tree = {
      tree_oid: trackedCoverage.tree_oid,
      object_format: trackedCoverage.object_format,
    };
    coverage.tracked_coverage_receipt = {
      schema: TRACKED_COVERAGE_SCHEMA,
      sha256: trackedCoverage.receipt_sha256,
    };
  }
  return { coverage, reconciliations, emptyFamilies: sortStrings(emptyFamilies) };
}

// ───────────────────────────── builder ─────────────────────────────

/**
 * Inventory unknowns that describe the observing machine rather than the
 * repository. A clock-skew note compares filesystem timestamps with the
 * inventory's `now`; both belong to the checkout, not to the source, and the
 * packet already keeps timestamps out of every artifact identity. Letting the
 * note through would make the semantic hash depend on where and when the tree
 * was copied, which is exactly what the semantic hash must not do.
 */
const NON_SEMANTIC_UNKNOWN_PREFIXES: readonly string[] = ["clock_skew:"];

/** The inventory unknowns that are about the repository, sorted. */
function semanticUnknowns(record: InventoryRecord): string[] {
  return sortStrings(
    record.unknowns.filter(
      (unknown) => !NON_SEMANTIC_UNKNOWN_PREFIXES.some((prefix) => unknown.startsWith(prefix)),
    ),
  );
}

/** Deterministic identity of the observation set, independent of where it was checked out. */
function snapshotSemanticHash(records: InventoryRecord[], sourceRevision: string): string {
  return semanticHash({
    source_revision: sourceRevision,
    observations: records.map((record) => ({
      relative_path: record.relative_path,
      artifact_type: record.artifact_type,
      content_hash: record.content_hash ?? UNKNOWN,
      unknowns: semanticUnknowns(record),
    })),
  });
}

/** Contract descriptor hash — changes whenever the emitted shape changes. */
const SCHEMA_HASH = semanticHash({
  packet_type: REPOSITORY_MODEL_PACKET_TYPE,
  packet_version: REPOSITORY_MODEL_PACKET_VERSION,
  shell: [
    "packet_type",
    "packet_version",
    "packet_id",
    "subject",
    "source_snapshot",
    "validation",
    "producer",
    "profile",
    "schema_hash",
    "semantic_hash",
    "artifact_hash",
    "payload_refs",
    "payload",
    // 1.2.0 adds the interpretation-coverage shell field (ADR-100).
    "interpretation_coverage",
  ],
  payload_domains: [
    "repositories",
    "artifacts",
    "capabilities",
    "relationships",
    "evidence",
    "diagnostics",
    // 1.1.0 adds semantic assertions as a first-class domain.
    "assertions",
  ],
  // Family assignment is a rule over the registry (ADR-100), so it participates
  // in the contract identity: reassigning an extractor changes the schema hash
  // rather than silently shifting the coverage domain's meaning.
  interpretation_coverage: {
    schema: INTERPRETATION_COVERAGE_SCHEMA,
    families: sortStrings(Object.keys(INTERPRETATION_FAMILY_EXTRACTOR_IDS)).map((familyId) => ({
      family_id: familyId,
      extractor_ids: sortStrings(INTERPRETATION_FAMILY_EXTRACTOR_IDS[familyId] ?? []),
    })),
  },
});

/** Profile hash — binds the observation policy that produced the packet. */
const PROFILE_HASH = semanticHash({
  id: PROFILE_ID,
  version: PROFILE_VERSION,
  evidence_source: "l9-meta-injector.inventory",
  artifact_scope: "files",
  folders_emitted_as_artifacts: false,
  ordering: "code-point",
  capabilities_require_evidence: true,
  relationships_require_evidence: true,
  absolute_paths_in_identity: false,
});

/**
 * Identity of the local-source observation policy.
 *
 * A local filesystem source is observed under different rules than a Git
 * checkout: archives are staged rather than extracted beside the source,
 * symlinks are recorded but never followed, and a resource budget bounds what an
 * archive may expand into. Those rules belong in packet identity, so a
 * local-source packet declares its own profile instead of borrowing the
 * repository-inventory one. Repository packets keep the identity they had.
 */
const LOCAL_SOURCE_PROFILE_ID = "meta-injector-local-source-observation";
const LOCAL_SOURCE_PROFILE_VERSION = "1.0.0";

function localSourceProfile(input: RepositoryModelLocalSourceInput): {
  id: string;
  version: string;
  hash: string;
} {
  return {
    id: LOCAL_SOURCE_PROFILE_ID,
    version: LOCAL_SOURCE_PROFILE_VERSION,
    hash: semanticHash({
      id: LOCAL_SOURCE_PROFILE_ID,
      version: LOCAL_SOURCE_PROFILE_VERSION,
      evidence_source: "l9-meta-injector.local-source",
      source_kind: input.sourceKind,
      archive_formats_expanded: ["zip"],
      archive_policy_version: input.archivePolicyVersion,
      archive_members_are_virtual_artifacts: true,
      archive_expansion_mutates_source: false,
      symlinks_followed: false,
      ordering: "code-point",
      absolute_paths_in_identity: false,
      scratch_paths_in_identity: false,
    }),
  };
}

interface EvidenceDraft {
  subjectId: string;
  field?: string;
  evidenceClass: RepositoryModelEvidenceClass;
  /** Defaults to `file`: every evidence record before ADR-082 read a file. */
  sourceType?: RepositoryModelEvidenceSourceType;
  sourceRef: RepositoryModelSourceRef;
  value: CanonicalValue;
  confidence: RepositoryModelConfidence;
}

function makeEvidence(
  draft: EvidenceDraft,
  producerVersion: string,
  generatedAt: string,
): RepositoryModelEvidenceRecord {
  // Identity mirrors the consumer's make_evidence_record: confidence and created_at
  // are deliberately excluded so an identical observation keeps an identical id.
  const identity = {
    subject_id: draft.subjectId,
    field: draft.field ?? null,
    stage: OBSERVATION_STAGE,
    evidence_class: draft.evidenceClass,
    source_type: draft.sourceType ?? "file",
    source_ref: draft.sourceRef,
    value: draft.value,
    producer: REPOSITORY_MODEL_PRODUCER_NAME,
    producer_version: producerVersion,
  };
  const record: RepositoryModelEvidenceRecord = {
    evidence_id: stableId("evidence", identity),
    subject_id: draft.subjectId,
    stage: OBSERVATION_STAGE,
    evidence_class: draft.evidenceClass,
    source_type: draft.sourceType ?? "file",
    source_ref: draft.sourceRef,
    value: draft.value,
    confidence: draft.confidence,
    producer: REPOSITORY_MODEL_PRODUCER_NAME,
    producer_version: producerVersion,
    created_at: generatedAt,
  };
  if (draft.field !== undefined) record.field = draft.field;
  return record;
}

/**
 * Build a Repository Model Packet from an inventory observation.
 *
 * Every emitted assertion traces back to a real repository observation. Domains with
 * no supporting evidence stay empty and are reported as diagnostics rather than filled
 * with plausible-looking inference.
 */
export function buildRepositoryModelPacket(
  input: RepositoryModelBuildInput,
): RepositoryModelPacket {
  const generatedAt = input.generatedAt ?? DEFAULT_GENERATED_AT;
  const producerVersion = input.producerVersion;
  if (!input.repositoryName) throw new Error("repository-model: repositoryName is required");
  if (!input.sourceRevision)
    throw new Error("repository-model: sourceRevision is required and is never inferred");
  if (!producerVersion) throw new Error("repository-model: producerVersion is required");

  if (input.trackedCoverage !== undefined) {
    const digestProblem = receiptDigestProblem(input.trackedCoverage.receipt_sha256);
    if (digestProblem !== undefined) {
      throw new Error(
        `repository-model: tracked-coverage-receipt-digest-invalid: ${digestProblem}`,
      );
    }
  }

  if (input.trackedCoverageReceiptBinding !== undefined) {
    const binding = input.trackedCoverageReceiptBinding;
    const tracked = input.trackedCoverage;
    const agrees =
      tracked !== undefined &&
      tracked.receipt_sha256 === binding.receipt_sha256 &&
      tracked.tree_oid === binding.tree_oid &&
      tracked.object_format === binding.object_format &&
      binding.repository_id === input.repositoryName &&
      binding.source_revision === input.sourceRevision &&
      binding.tree_observation === BOUND_TREE_OBSERVATION &&
      input.trackedCoverageReconciliation !== undefined &&
      input.interpretation !== undefined;
    if (!agrees) {
      throw new Error(
        "repository-model: tracked-coverage-binding-inconsistent: the receipt binding must equal the tracked coverage, repository name and source revision of an interpreted packet whose tree was read from the object database, and carry the receipt's tracked population for reconciliation",
      );
    }
  } else if (input.trackedCoverageReconciliation !== undefined) {
    throw new Error(
      "repository-model: tracked-coverage-reconciliation-unbound: coverage is reconciled only against a verified receipt binding (ADR-106 part P)",
    );
  }

  const repositoryId = `repo:${input.repositoryName}`;
  // Folders carry no artifact identity of their own; they are reported as a diagnostic
  // rather than silently dropped.
  const allRecords = [...input.inventory.records].sort((a, b) =>
    compareCodePoints(a.relative_path, b.relative_path),
  );
  const fileRecords = allRecords.filter((record) => record.artifact_type !== "folder");
  const folderCount = allRecords.length - fileRecords.length;

  const coverageBuild = input.interpretation
    ? buildInterpretationCoverage(
        input.interpretation,
        fileRecords,
        input.trackedCoverage,
        input.trackedCoverageReconciliation,
      )
    : undefined;
  const interpretationCoverage = coverageBuild?.coverage;

  const snapshotHash = snapshotSemanticHash(fileRecords, input.sourceRevision);
  const packetRef = `urn:l9:meta-injector:${input.repositoryName}:${snapshotHash}`;

  const evidence: RepositoryModelEvidenceRecord[] = [];
  const artifacts: RepositoryModelArtifactRecord[] = [];
  const relationships: RepositoryModelEdgeRecord[] = [];
  const diagnostics: RepositoryModelDiagnostic[] = [];

  const languages = new Map<string, string>(); // language -> first evidencing path
  const packageManagers = new Map<string, string>();
  const ambiguousManifests = new Map<string, string>(); // manifest filename -> first evidencing path
  const workflows: string[] = [];
  const adrRefs: string[] = [];
  const governanceRefs: string[] = [];
  let unhashedCount = 0;

  for (const record of fileRecords) {
    const relativePath = record.relative_path;
    const hashed = record.content_hash !== null;
    if (!hashed) unhashedCount++;
    const contentHash = hashed ? `${SHA_PREFIX}${record.content_hash}` : UNKNOWN;
    const artifactId = repositoryModelArtifactId(repositoryId, relativePath);
    const recordConfidence = artifactConfidence(record.classification_confidence, hashed);

    const observation = makeEvidence(
      {
        subjectId: artifactId,
        field: "artifact_type",
        evidenceClass: "observed",
        sourceRef: {
          source_path: relativePath,
          source_revision: input.sourceRevision,
          ...(hashed ? { content_hash: contentHash } : {}),
        },
        value: {
          artifact_type: record.artifact_type,
          ...(record.evidence_excerpt !== null
            ? { evidence_excerpt: record.evidence_excerpt }
            : {}),
        },
        confidence: recordConfidence,
      },
      producerVersion,
      generatedAt,
    );
    evidence.push(observation);

    const artifact: RepositoryModelArtifactRecord = {
      artifact_id: artifactId,
      repository_id: repositoryId,
      source_path: relativePath,
      artifact_type: record.artifact_type,
      content_hash: contentHash,
      capabilities: [],
      dependencies: [],
      evidence_refs: [observation.evidence_id],
      packet_ref: packetRef,
      confidence: recordConfidence,
    };
    const family = FAMILY_BY_INVENTORY_TYPE[record.artifact_type];
    if (family !== undefined) artifact.family = family;
    artifacts.push(artifact);

    // CONTAINS is the one relationship the inventory directly observed: this repository
    // contains this file. Nothing beyond that is asserted.
    const edgeIdentity = { source_id: repositoryId, target_id: artifactId, edge_type: "CONTAINS" };
    relationships.push({
      edge_id: stableId("edge", edgeIdentity),
      source_id: repositoryId,
      target_id: artifactId,
      edge_type: "CONTAINS",
      direction: "outbound",
      properties: {},
      evidence_refs: [observation.evidence_id],
      confidence: recordConfidence,
    });

    // Preserve every inventory unknown about the repository as an explicit
    // diagnostic. Machine-clock notes stay in the inventory, not in the packet.
    for (const unknown of semanticUnknowns(record)) {
      diagnostics.push({
        code: "inventory-unknown",
        severity: "warning",
        message: `Inventory recorded an unknown for ${relativePath}: ${unknown}`,
        stage: OBSERVATION_STAGE,
        category: "observation",
        subject_id: artifactId,
        evidence_refs: [observation.evidence_id],
        details: { source_path: relativePath, unknown },
      });
    }

    const extension = (record.extension ?? "").toLowerCase();
    const language = LANGUAGE_BY_EXTENSION[extension];
    if (language !== undefined && !languages.has(language)) languages.set(language, relativePath);
    // Repository-level facts are root-anchored (ADR-062). Languages stay an aggregate
    // over every observed file; workflows are already anchored at `.github/workflows/`.
    if (isRepositoryRootPath(relativePath)) {
      const manager = PACKAGE_MANAGER_BY_FILENAME[record.file_name];
      if (manager !== undefined && !packageManagers.has(manager))
        packageManagers.set(manager, relativePath);
      if (
        AMBIGUOUS_PACKAGE_MANIFESTS.has(record.file_name) &&
        !ambiguousManifests.has(record.file_name)
      ) {
        ambiguousManifests.set(record.file_name, relativePath);
      }
    }
    if (isWorkflowPath(relativePath)) workflows.push(relativePath);
    if (isAdrPath(relativePath)) adrRefs.push(relativePath);
    if (GOVERNANCE_FILENAMES.has(record.file_name) && isGovernanceLocation(relativePath)) {
      governanceRefs.push(relativePath);
    }
  }

  // Archive provenance. Members already exist as artifacts because acquisition
  // reported them as inventory records; what is added here is the ancestry that
  // binds each member to the archive it came from, and each nested archive to the
  // archive that contained it, all the way back to a physical source file.
  const emittedArtifactIds = new Set(artifacts.map((artifact) => artifact.artifact_id));
  const artifactIdFor = (sourcePath: string): string =>
    repositoryModelArtifactId(repositoryId, sourcePath);

  if (input.localSource) {
    const local = input.localSource;
    // A local source is not a Git checkout, and nothing here should be read as a
    // claim that one exists. The observation states what it observed.
    diagnostics.push({
      code: "local-source-observation",
      severity: "info",
      message:
        `This packet describes a local ${local.sourceKind} source observed read-only; ` +
        "no Git repository is claimed and the source revision uses a local-source scheme.",
      stage: OBSERVATION_STAGE,
      category: "observation",
      subject_id: repositoryId,
      details: {
        source_kind: local.sourceKind,
        source_revision: input.sourceRevision,
        archive_policy_version: local.archivePolicyVersion,
        archives_observed: local.archives.length,
        archive_members_observed: local.members.length,
      },
    });

    for (const archive of [...local.archives].sort((a, b) =>
      compareCodePoints(a.sourcePath, b.sourcePath),
    )) {
      if (archive.expanded) continue;
      // A held archive is still an observation: its bytes were hashed, its members
      // were not claimed, and the reason is explicit rather than an absence.
      diagnostics.push({
        code: "archive-held",
        severity: "warning",
        message:
          `Archive ${archive.sourcePath} was observed and hashed but not expanded; ` +
          "none of its members are claimed as observed.",
        stage: OBSERVATION_STAGE,
        category: "observation",
        subject_id: emittedArtifactIds.has(artifactIdFor(archive.sourcePath))
          ? artifactIdFor(archive.sourcePath)
          : repositoryId,
        details: {
          source_path: archive.sourcePath,
          archive_digest: archive.contentHash,
          nested_depth: archive.nestedDepth,
          hold_codes: sortStrings(archive.holdCodes),
        },
      });
    }

    const orderedMembers = [...local.members].sort((a, b) =>
      compareCodePoints(a.virtualSourcePath, b.virtualSourcePath),
    );
    for (const member of orderedMembers) {
      const memberArtifactId = artifactIdFor(member.virtualSourcePath);
      const archiveArtifactId = artifactIdFor(member.parentArchivePath);
      if (!emittedArtifactIds.has(memberArtifactId) || !emittedArtifactIds.has(archiveArtifactId)) {
        // An edge whose endpoints are not both emitted would not resolve, so the
        // gap is reported instead of asserted.
        diagnostics.push({
          code: "archive-provenance-unresolved",
          severity: "warning",
          message:
            `Archive member ${member.virtualSourcePath} could not be linked to ` +
            `${member.parentArchivePath}; one endpoint is not an emitted artifact.`,
          stage: OBSERVATION_STAGE,
          category: "coverage",
          subject_id: repositoryId,
          details: {
            member_path: member.virtualSourcePath,
            archive_path: member.parentArchivePath,
          },
        });
        continue;
      }
      // Member identity is the triple the contract requires: which archive, which
      // path inside it, and which exact bytes. It deliberately excludes anything
      // about where the member was staged.
      const memberId = stableId("member", {
        parent_archive_hash: member.parentArchiveHash,
        member_path: member.memberPath,
        member_content_hash: member.contentHash,
      });
      const provenance = makeEvidence(
        {
          subjectId: memberArtifactId,
          field: "derived_from",
          evidenceClass: "observed",
          sourceRef: {
            source_path: member.virtualSourcePath,
            source_revision: input.sourceRevision,
            content_hash: member.contentHash,
          },
          value: {
            member_id: memberId,
            member_path: member.memberPath,
            nested_depth: member.nestedDepth,
            archive_digest: member.parentArchiveHash,
            archive_source_path: member.parentArchivePath,
          },
          confidence: DERIVED_CONFIDENCE,
        },
        producerVersion,
        generatedAt,
      );
      evidence.push(provenance);

      const derivedIdentity = {
        source_id: memberArtifactId,
        target_id: archiveArtifactId,
        edge_type: "DERIVED_FROM",
      };
      relationships.push({
        edge_id: stableId("edge", derivedIdentity),
        source_id: memberArtifactId,
        target_id: archiveArtifactId,
        edge_type: "DERIVED_FROM",
        direction: "outbound",
        properties: {
          member_id: memberId,
          member_path: member.memberPath,
          nested_depth: member.nestedDepth,
          archive_digest: member.parentArchiveHash,
        },
        evidence_refs: [provenance.evidence_id],
        confidence: DERIVED_CONFIDENCE,
      });
    }

    for (const diagnostic of [...local.diagnostics].sort(
      (a, b) =>
        compareCodePoints(a.code, b.code) ||
        compareCodePoints(a.sourcePath ?? "", b.sourcePath ?? "") ||
        compareCodePoints(a.message, b.message),
    )) {
      const subjectId =
        diagnostic.sourcePath !== undefined &&
        emittedArtifactIds.has(artifactIdFor(diagnostic.sourcePath))
          ? artifactIdFor(diagnostic.sourcePath)
          : repositoryId;
      diagnostics.push({
        code: diagnostic.code,
        severity: diagnostic.severity,
        message: diagnostic.message,
        stage: OBSERVATION_STAGE,
        category: "observation",
        subject_id: subjectId,
        details: diagnostic.sourcePath !== undefined ? { source_path: diagnostic.sourcePath } : {},
      });
    }
  }

  // The repository itself is an observation: the inventory walked this tree at this
  // revision and saw exactly these artifacts. The repository record claims
  // validated-machine authority, and the consumer refuses such a claim that carries
  // no evidence, so this record exists even when no derived fact below does.
  const repositoryEvidenceRefs: string[] = [];
  const repositoryObservation = makeEvidence(
    {
      subjectId: repositoryId,
      field: "artifact_ids",
      evidenceClass: "observed",
      sourceRef: { source_path: ".", source_revision: input.sourceRevision },
      value: { artifact_count: fileRecords.length, snapshot_semantic_hash: snapshotHash },
      confidence: REPOSITORY_CONFIDENCE,
    },
    producerVersion,
    generatedAt,
  );
  evidence.push(repositoryObservation);
  repositoryEvidenceRefs.push(repositoryObservation.evidence_id);

  // Semantic Foundation binding (ADR-082). The authority file lives under `.l9/`,
  // which inventory never emits as an artifact, so nothing here is filed against
  // an artifact that is not in this packet: the binding is evidence about the
  // repository, citing the exact authority bytes. What the file declares stays
  // declared — product identity is never written into `owner_ids` or
  // `repository_id`, and a verified digest is a separate validation record that
  // grants no admission.
  const binding = input.semanticBinding;
  const bindingDeclared =
    binding?.status === "bound" && binding.semanticFoundation && binding.product;
  if (binding && bindingDeclared && binding.semanticFoundation && binding.product) {
    const foundation = binding.semanticFoundation;
    const bindingRef: RepositoryModelSourceRef = {
      source_path: binding.bindingPath,
      source_revision: input.sourceRevision,
      ...(binding.bindingDigest ? { content_hash: binding.bindingDigest } : {}),
    };
    const declaredBinding = makeEvidence(
      {
        subjectId: repositoryId,
        field: "semantic_binding",
        evidenceClass: "declared",
        sourceRef: bindingRef,
        value: {
          authority_schema: binding.authoritySchema ?? UNKNOWN,
          semantic_foundation: {
            repository: foundation.repository,
            revision: foundation.revision,
            release: foundation.release,
            admission: foundation.admission,
            ledgers: Object.fromEntries(
              Object.keys(foundation.ledgers)
                .sort(compareCodePoints)
                .map((id) => [id, foundation.ledgers[id]]),
            ),
          },
          // Declared, as written. Neither value is resolved against an identity
          // registry here, and neither becomes an owner or repository identity.
          product: {
            id: binding.product.id,
            owner: binding.product.owner,
            kind: binding.product.kind,
            archetype: binding.product.archetype,
          },
        },
        confidence: confidence("medium", "direct", "declared", "source", "partial"),
      },
      producerVersion,
      generatedAt,
    );
    evidence.push(declaredBinding);
    repositoryEvidenceRefs.push(declaredBinding.evidence_id);

    if (binding.verification.status === "verified") {
      const verifiedBinding = makeEvidence(
        {
          subjectId: repositoryId,
          field: "semantic_binding.verification",
          evidenceClass: "validated",
          sourceType: "validation",
          sourceRef: bindingRef,
          value: {
            status: "verified",
            scope: [...SEMANTIC_BINDING_VERIFICATION_SCOPE],
            foundation_revision: foundation.revision,
            ledgers_verified: binding.verification.ledgersVerified ?? 0,
            admission: foundation.admission,
            // Digest identity is not semantic admission (ADR-052): stated, not implied.
            admission_granted_by_verification: false,
          },
          confidence: confidence(
            "high",
            "direct",
            "deterministic",
            "validated-machine",
            "sufficient",
          ),
        },
        producerVersion,
        generatedAt,
      );
      evidence.push(verifiedBinding);
      repositoryEvidenceRefs.push(verifiedBinding.evidence_id);
    } else {
      diagnostics.push({
        code: "semantic-binding-unverified",
        severity: "info",
        message:
          "The Semantic Foundation binding is declared but its cited ledgers were not verified; no Foundation checkout was supplied.",
        stage: OBSERVATION_STAGE,
        category: "authority",
        subject_id: repositoryId,
        evidence_refs: [declaredBinding.evidence_id],
        details: { verification: binding.verification.status },
      });
    }
    if (foundation.admission !== "admitted") {
      diagnostics.push({
        code: "semantic-binding-not-admitted",
        severity: "info",
        message: `The bound Semantic Foundation admission is '${foundation.admission}'; its semantics are cited, not admitted.`,
        stage: OBSERVATION_STAGE,
        category: "authority",
        subject_id: repositoryId,
        evidence_refs: [declaredBinding.evidence_id],
        details: { admission: foundation.admission, release: foundation.release },
      });
    }
  }
  if (binding) {
    for (const item of [...binding.conflicts].sort(
      (a, b) => compareCodePoints(a.code, b.code) || compareCodePoints(a.message, b.message),
    )) {
      diagnostics.push({
        code: "semantic-binding-conflict",
        severity: "error",
        message: item.message,
        stage: OBSERVATION_STAGE,
        category: "authority",
        subject_id: repositoryId,
        details: { conflict_code: item.code, binding_path: binding.bindingPath },
      });
    }
    if (binding.status !== "bound") {
      const messages: Record<Exclude<SemanticBindingObservation["status"], "bound">, string> = {
        unbound: `No ${binding.bindingPath} is present; the repository's Semantic Foundation binding is unresolved.`,
        v1: `${binding.bindingPath} is l9.meta-authority/v1, which declares no Semantic Foundation binding.`,
        invalid: `${binding.bindingPath} is present but invalid; no binding is claimed from it.`,
      };
      diagnostics.push({
        code: "semantic-binding-unresolved",
        severity: binding.status === "invalid" ? "warning" : "info",
        message: messages[binding.status],
        stage: OBSERVATION_STAGE,
        category: "authority",
        subject_id: repositoryId,
        details: {
          binding_status: binding.status,
          binding_path: binding.bindingPath,
          ...(binding.authoritySchema ? { authority_schema: binding.authoritySchema } : {}),
        },
      });
    }
  }

  // Repository-level facts derived from observed paths, each with its own evidence.
  const addDerived = (field: string, value: string, sourcePath: string): void => {
    const record = makeEvidence(
      {
        subjectId: repositoryId,
        field,
        evidenceClass: "derived",
        sourceRef: { source_path: sourcePath, source_revision: input.sourceRevision },
        value,
        confidence: DERIVED_CONFIDENCE,
      },
      producerVersion,
      generatedAt,
    );
    evidence.push(record);
    repositoryEvidenceRefs.push(record.evidence_id);
  };
  for (const language of sortStrings(languages.keys()))
    addDerived("languages", language, languages.get(language) as string);
  for (const manager of sortStrings(packageManagers.keys()))
    addDerived("package_managers", manager, packageManagers.get(manager) as string);
  for (const workflow of sortStrings(workflows)) addDerived("workflows", workflow, workflow);
  for (const adr of sortStrings(adrRefs)) addDerived("adr_refs", adr, adr);
  for (const governance of sortStrings(governanceRefs))
    addDerived("governance_refs", governance, governance);

  const artifactIds = artifacts.map((artifact) => artifact.artifact_id);
  const repository: RepositoryModelRepositoryRecord = {
    repository_id: repositoryId,
    name: input.repositoryName,
    source_revision: input.sourceRevision,
    packet_ref: packetRef,
    // Role classification is not derivable from inventory evidence alone. `unknown` is
    // the contract's explicit "not established" value, and it stays that way.
    primary_role: "unknown",
    secondary_roles: [],
    languages: sortStrings(languages.keys()),
    package_managers: sortStrings(packageManagers.keys()),
    entrypoints: [],
    workflows: sortStrings(workflows),
    adr_refs: sortStrings(adrRefs),
    governance_refs: sortStrings(governanceRefs),
    capability_ids: [],
    artifact_ids: artifactIds,
    upstream_repository_ids: [],
    downstream_repository_ids: [],
    unresolved_dependencies: [],
    owner_ids: [],
    evidence_refs: repositoryEvidenceRefs,
    confidence: REPOSITORY_CONFIDENCE,
  };

  // Report — rather than invent — everything the inventory could not establish.
  //
  // Dependencies are the one field interpretation can answer: a `package.dependency`
  // assertion against this repository is a declared, line-cited claim the consumer
  // projects into a DEPENDS_ON relationship itself (ADR-055). The diagnostic is
  // emitted only while no such claim exists, so a packet never reports a field as
  // unsupported on the same page it asserts it. Entrypoints wait for a consumer
  // predicate; the producer does not invent one.
  const declaresDependencies = (input.interpretation?.assertions ?? []).some(
    (assertion) =>
      assertion.predicate === "package.dependency" && assertion.subject_id === repositoryId,
  );
  const unsupported: [string, string][] = [
    [
      "primary_role",
      "Repository role is not derivable from inventory evidence; primary_role stays 'unknown'.",
    ],
    [
      "capabilities",
      "No capability evidence is available to this producer; capabilities is empty by policy.",
    ],
    [
      "entrypoints",
      "Entrypoints require package-manifest interpretation beyond inventory observation.",
    ],
    [
      "owner_ids",
      bindingDeclared
        ? "Ownership is not promoted from the semantic binding: product.owner is carried as declared evidence, not as owner_ids."
        : "Ownership is not observable from inventory evidence.",
    ],
    // Once a manifest declares a dependency the repository-level gap above is
    // withdrawn, but every artifact's `dependencies` array is still empty: this
    // producer never populates it. Without a statement a consumer would read the
    // empty array as "observed none" beside the very claims that contradict it
    // (D-04, L9-UNKNOWN-001), so the unpopulated array is reported explicitly.
    ...(declaresDependencies
      ? [
          [
            "artifact.dependencies",
            "Artifact dependencies arrays are not populated by this producer; declared dependencies are carried as line-cited package.dependency and package.local_path assertions.",
          ] as [string, string],
        ]
      : [
          [
            "dependencies",
            "No package manifest declared a dependency; dependency claims require manifest interpretation.",
          ] as [string, string],
        ]),
  ];
  for (const [field, message] of unsupported) {
    diagnostics.push({
      code: "unsupported-by-evidence",
      severity: "info",
      message,
      stage: OBSERVATION_STAGE,
      category: "coverage",
      subject_id: repositoryId,
      details: { field },
    });
  }
  // A shared manifest filename is observable; the manager behind it is not.
  for (const fileName of sortStrings(ambiguousManifests.keys())) {
    const sourcePath = ambiguousManifests.get(fileName) as string;
    diagnostics.push({
      code: "unsupported-by-evidence",
      severity: "info",
      message: `${sourcePath} does not identify a package manager by filename alone; manifest interpretation is required.`,
      stage: OBSERVATION_STAGE,
      category: "coverage",
      subject_id: repositoryId,
      details: { field: "package_managers", source_path: sourcePath },
    });
  }
  if (folderCount > 0) {
    diagnostics.push({
      code: "folders-not-emitted",
      severity: "info",
      message: `${folderCount} observed directories are not emitted as artifacts; only files carry artifact identity.`,
      stage: OBSERVATION_STAGE,
      category: "coverage",
      subject_id: repositoryId,
      details: { directory_count: folderCount },
    });
  }
  if (unhashedCount > 0) {
    diagnostics.push({
      code: "content-hash-unavailable",
      severity: "warning",
      message: `${unhashedCount} observed files have no content hash; their content_hash is the explicit Unknown value.`,
      stage: OBSERVATION_STAGE,
      category: "observation",
      subject_id: repositoryId,
      details: { artifact_count: unhashedCount, placeholder: UNKNOWN },
    });
  }
  for (const skipped of sortStrings(input.inventory.skippedDirs)) {
    // Both producers (inventory and local-source acquisition) record an unreadable
    // directory as `<repository-relative POSIX dir>: <errno code>`, so the entry is
    // already machine-independent; it is only split here, never scrubbed.
    const separator = skipped.lastIndexOf(": ");
    const details: Record<string, CanonicalValue> =
      separator < 0
        ? { directory: skipped }
        : { directory: skipped.slice(0, separator), reason: skipped.slice(separator + 2) };
    diagnostics.push({
      code: "directory-unreadable",
      severity: "error",
      message: `A directory could not be read during observation; its subtree is absent from this packet: ${skipped}`,
      stage: OBSERVATION_STAGE,
      category: "coverage",
      subject_id: repositoryId,
      details,
    });
  }
  if (input.inventory.omittedPaths.length > 0) {
    diagnostics.push({
      code: "paths-omitted",
      severity: "info",
      message: `${input.inventory.omittedPaths.length} paths were excluded by the omit policy and are absent from this packet.`,
      stage: OBSERVATION_STAGE,
      category: "coverage",
      subject_id: repositoryId,
      details: { omitted_count: input.inventory.omittedPaths.length },
    });
  }

  // Interpretation diagnostics (ADR-082). A construct an extractor could not read,
  // a file it was not allowed to open, or syntax outside its grammar is a fact
  // about coverage; dropping it would let an absent assertion read as an absent
  // construct. Each one is filed against the artifact it concerns when that
  // artifact is in this packet.
  for (const item of input.interpretation?.diagnostics ?? []) {
    const subjectId =
      item.source_path !== undefined && emittedArtifactIds.has(artifactIdFor(item.source_path))
        ? artifactIdFor(item.source_path)
        : repositoryId;
    diagnostics.push({
      code: item.code,
      severity: item.severity,
      message: item.message,
      stage: INTERPRETATION_STAGE,
      category: "interpretation",
      subject_id: subjectId,
      details: {
        ...(item.source_path !== undefined ? { source_path: item.source_path } : {}),
        ...(item.extractor_id !== undefined ? { extractor_id: item.extractor_id } : {}),
      },
    });
  }

  // ADR-100 coverage diagnostics. The coverage domain is the machine-readable
  // signal; these two make the gaps that would otherwise stay silent explicit.
  if (interpretationCoverage !== undefined) {
    const binding = input.trackedCoverageReceiptBinding;
    if (binding !== undefined) {
      diagnostics.push({
        code: "tracked-coverage-receipt-bound",
        severity: "info",
        message:
          "Interpretation coverage is bound to a verified tracked-coverage receipt: its bytes, repository, revision, tree id and object format were checked against the claimed revision's object database, and the packet was observed from that revision's tree in the object database, never the checkout (ADR-106). A consumer re-verifies the binding from the receipt bytes alone.",
        stage: OBSERVATION_STAGE,
        category: "coverage",
        subject_id: repositoryId,
        details: {
          schema: binding.schema,
          receipt_sha256: binding.receipt_sha256,
          repository_id: binding.repository_id,
          source_revision: binding.source_revision,
          tree_oid: binding.tree_oid,
          object_format: binding.object_format,
          tree_observation: binding.tree_observation,
        },
      });
    }
    for (const [familyId, reconciled] of [...(coverageBuild?.reconciliations ?? [])].sort(
      ([a], [b]) => compareCodePoints(a, b),
    )) {
      diagnostics.push({
        code: COVERAGE_RECONCILED_CODE,
        severity: "warning",
        message: `Extractor family ${familyId} claims tracked paths of the bound revision that it did not interpret: ${reconciled.not_observed.length} not observed, ${reconciled.unparsed.length} not parsed, ${reconciled.unsupported_grammar.length} in a grammar no extractor reads. The family is never complete over them (ADR-106).`,
        stage: OBSERVATION_STAGE,
        category: "coverage",
        subject_id: repositoryId,
        details: {
          family_id: familyId,
          not_observed_count: reconciled.not_observed.length,
          unparsed_count: reconciled.unparsed.length,
          unsupported_grammar_count: reconciled.unsupported_grammar.length,
          not_observed: reconciled.not_observed.slice(0, RECONCILED_PATH_LIST_LIMIT),
          unparsed: reconciled.unparsed.slice(0, RECONCILED_PATH_LIST_LIMIT),
          unsupported_grammar: reconciled.unsupported_grammar.slice(0, RECONCILED_PATH_LIST_LIMIT),
        },
      });
    }
    if ((coverageBuild?.emptyFamilies.length ?? 0) > 0) {
      diagnostics.push({
        code: COVERAGE_SCOPE_EMPTY_CODE,
        severity: "info",
        message:
          "One or more extractor families claim no tracked path of the bound revision; their empty scope is reported rather than read as complete coverage (ADR-106).",
        stage: OBSERVATION_STAGE,
        category: "coverage",
        subject_id: repositoryId,
        details: { families: coverageBuild?.emptyFamilies ?? [] },
      });
    }
    if (input.trackedCoverage === undefined) {
      diagnostics.push({
        code: "interpretation-coverage-unbound",
        severity: "info",
        message:
          "Interpretation coverage is not bound to a tracked Git tree; no tracked-coverage receipt is referenced, so a consumer cannot prove the pass ran over a complete tracked population.",
        stage: OBSERVATION_STAGE,
        category: "coverage",
        subject_id: repositoryId,
        details: { schema: INTERPRETATION_COVERAGE_SCHEMA },
      });
    }
    const partialFamilies = interpretationCoverage.families.filter(
      (family) => family.scope_status === "partial",
    );
    if (partialFamilies.length > 0) {
      diagnostics.push({
        code: "interpretation-coverage-partial",
        severity: "info",
        message:
          "One or more extractor families were consulted with skipped candidate files; the interpretation_coverage domain carries the per-family skip breakdown.",
        stage: OBSERVATION_STAGE,
        category: "coverage",
        subject_id: repositoryId,
        details: { families: sortStrings(partialFamilies.map((family) => family.family_id)) },
      });
    }
  }

  const payload: RepositoryModelPayload = {
    repositories: [repository],
    artifacts,
    capabilities: [],
    relationships: relationships.sort((a, b) => compareCodePoints(a.edge_id, b.edge_id)),
    evidence: evidence.sort((a, b) => compareCodePoints(a.evidence_id, b.evidence_id)),
    diagnostics: diagnostics.sort(
      (a, b) =>
        compareCodePoints(a.code, b.code) ||
        compareCodePoints(a.subject_id ?? "", b.subject_id ?? "") ||
        compareCodePoints(a.message, b.message),
    ),
    // Already ordered by the interpretation pass; re-sorted here so the packet's
    // ordering guarantee does not depend on the producer of the input.
    //
    // The subject each assertion arrived with is preserved. Rewriting every
    // subject to the repository — which this builder used to do — collapsed
    // "this plan declares itself WIP" into "the repository declares itself WIP",
    // which is a different and much weaker claim. Validation below refuses an
    // assertion whose subject is neither an emitted repository nor an emitted
    // artifact, so preserving the subject cannot strand one.
    assertions: [...(input.interpretation?.assertions ?? [])].sort(
      (a, b) =>
        compareCodePoints(a.source_path, b.source_path) ||
        a.source_range.start_line - b.source_range.start_line ||
        compareCodePoints(a.predicate, b.predicate) ||
        compareCodePoints(a.object, b.object) ||
        compareCodePoints(a.extractor_id, b.extractor_id) ||
        compareCodePoints(a.subject_id, b.subject_id),
    ),
  };

  const shell = {
    packet_type: REPOSITORY_MODEL_PACKET_TYPE,
    packet_version: REPOSITORY_MODEL_PACKET_VERSION,
    subject: { repository_id: repositoryId },
    source_snapshot: { revision: input.sourceRevision, semantic_hash: snapshotHash },
    producer: { name: REPOSITORY_MODEL_PRODUCER_NAME, version: producerVersion },
    profile: input.localSource
      ? localSourceProfile(input.localSource)
      : { id: PROFILE_ID, version: PROFILE_VERSION, hash: PROFILE_HASH },
    schema_hash: SCHEMA_HASH,
    payload_refs: {},
    payload,
    // Bound into semantic identity only when interpretation ran, so a packet
    // built without it keeps the identity it had before the profile existed.
    // The coverage domain follows the same presence rule (ADR-100).
    ...(input.interpretation
      ? {
          interpretation_profile: {
            profile_id: input.interpretation.profile.profile_id,
            profile_version: input.interpretation.profile.profile_version,
            profile_hash: input.interpretation.profile.profile_hash,
            extractor_versions: input.interpretation.profile.extractor_versions,
          },
        }
      : {}),
    ...(interpretationCoverage !== undefined
      ? { interpretation_coverage: interpretationCoverage }
      : {}),
  };
  // The consumer's semantic view is exactly these fields; `validation` and the
  // identity/volatile fields are excluded on both sides.
  const packetSemanticHash = semanticHash(shell);

  const built: RepositoryModelPacket = {
    ...shell,
    packet_id: `packet:${packetSemanticHash.slice(SHA_PREFIX.length)}`,
    validation: { status: "not_run" },
    semantic_hash: packetSemanticHash,
    // Informational content identity of the canonical payload bytes.
    artifact_hash: artifactHash(Buffer.from(canonicalJson(payload), "utf8")),
  };
  // The stamp reports a validation that ran, never a hoped-for outcome. No receipt
  // exists until the packet is emitted, so none is referenced here; emission adds
  // the reference beside the receipt it writes. `validation` is outside semantic
  // identity, so a valid packet's id is unchanged by stamping it.
  return { ...built, validation: { status: validateRepositoryModelPacket(built).status } };
}

// ───────────────────────────── producer-side validation ─────────────────────────────

function check(
  checkId: string,
  checkClass: RepositoryModelValidationCheck["check_class"],
  rule: string,
  ok: boolean,
  message: string,
  details: Record<string, CanonicalValue> = {},
): RepositoryModelValidationCheck {
  return {
    check_id: checkId,
    check_class: checkClass,
    rule,
    status: ok ? "passed" : "failed",
    message,
    evidence_refs: [],
    details,
  };
}

/**
 * Validate a packet against the contract this producer is responsible for, before it
 * ever reaches a consumer. Failures are reported, never repaired silently.
 */
export function validateRepositoryModelPacket(
  packet: RepositoryModelPacket,
): RepositoryModelValidationResult {
  const checks: RepositoryModelValidationCheck[] = [];

  checks.push(
    check(
      "packet-type",
      "schema",
      "packet_type_is_repository_model",
      packet.packet_type === REPOSITORY_MODEL_PACKET_TYPE,
      `packet_type is ${packet.packet_type}`,
    ),
  );
  checks.push(
    check(
      "packet-version",
      "schema",
      "packet_version_is_supported",
      packet.packet_version === REPOSITORY_MODEL_PACKET_VERSION,
      `packet_version is ${packet.packet_version}`,
    ),
  );
  checks.push(
    check(
      "source-revision",
      "schema",
      "source_revision_is_explicit",
      packet.source_snapshot.revision.length > 0,
      "source snapshot revision is present",
    ),
  );
  checks.push(
    check(
      "payload-present",
      "schema",
      "payload_is_resolved",
      packet.payload !== undefined && packet.payload !== null,
      "payload is inline and resolved",
    ),
  );

  const { payload } = packet;
  const recomputed = semanticHash({
    packet_type: packet.packet_type,
    packet_version: packet.packet_version,
    subject: packet.subject,
    source_snapshot: packet.source_snapshot,
    producer: packet.producer,
    profile: packet.profile,
    schema_hash: packet.schema_hash,
    payload_refs: packet.payload_refs,
    payload,
    // Mirrors the producer: the interpretation profile participates in identity
    // exactly when it is present, and an absent one is omitted rather than
    // hashed as null, so an inventory-only packet keeps its prior identity.
    ...(packet.interpretation_profile
      ? { interpretation_profile: packet.interpretation_profile }
      : {}),
    ...(packet.interpretation_coverage
      ? { interpretation_coverage: packet.interpretation_coverage }
      : {}),
  });
  checks.push(
    check(
      "semantic-hash",
      "invariant",
      "semantic_hash_is_reproducible",
      recomputed === packet.semantic_hash,
      "declared semantic hash matches recomputation",
      { declared: packet.semantic_hash, calculated: recomputed },
    ),
  );
  checks.push(
    check(
      "packet-id",
      "invariant",
      "packet_id_is_semantically_derived",
      packet.packet_id === `packet:${packet.semantic_hash.slice(SHA_PREFIX.length)}`,
      "packet id is derived from the semantic hash",
    ),
  );

  const absolute = payload.artifacts.filter(
    (a) =>
      a.source_path.startsWith("/") ||
      /^[A-Za-z]:[\\/]/.test(a.source_path) ||
      a.source_path.includes("\\"),
  );
  checks.push(
    check(
      "portable-paths",
      "invariant",
      "source_paths_are_repository_relative",
      absolute.length === 0,
      "every artifact source path is a portable repository-relative POSIX path",
      { offending_count: absolute.length },
    ),
  );

  const orderedArtifacts = payload.artifacts.every(
    (a, i) => i === 0 || compareCodePoints(payload.artifacts[i - 1].source_path, a.source_path) < 0,
  );
  checks.push(
    check(
      "stable-ordering",
      "invariant",
      "ordering_is_explicit_and_stable",
      orderedArtifacts,
      "artifacts are ordered by repository-relative path",
    ),
  );

  // An assertion without a resolvable, hashed span is not evidence of anything,
  // so the producer refuses to emit one rather than letting it reach a consumer.
  const unsupportedAssertions = payload.assertions.filter(
    (assertion) =>
      !assertion.source_path ||
      !/^sha256:[a-f0-9]{64}$/.test(assertion.source_content_hash) ||
      assertion.source_range.start_line < 1 ||
      assertion.source_range.end_line < assertion.source_range.start_line ||
      assertion.evidence_excerpt.length === 0 ||
      !assertion.extractor_id,
  );
  checks.push(
    check(
      "assertion-evidence",
      "evidence",
      "assertions_cite_exact_sources",
      unsupportedAssertions.length === 0,
      "every assertion cites an exact source span and a hashed source file",
      { unsupported_count: unsupportedAssertions.length },
    ),
  );

  // An assertion may attach to the repository as a whole or to one artifact in
  // it. Both are emitted records in this packet, and an assertion pointing at
  // neither would be a claim about something the consumer cannot resolve.
  const assertionSubjects = new Set<string>([
    ...payload.repositories.map((r) => r.repository_id),
    ...payload.artifacts.map((a) => a.artifact_id),
  ]);
  const orphanAssertions = payload.assertions.filter(
    (assertion) => !assertionSubjects.has(assertion.subject_id),
  );
  checks.push(
    check(
      "assertion-subject",
      "cross-reference",
      "assertions_resolve_to_a_subject",
      orphanAssertions.length === 0,
      "every assertion attaches to a repository or an artifact in this packet",
      { orphan_count: orphanAssertions.length },
    ),
  );

  // ADR-082: an assertion is a source claim. Its authority can be no higher than
  // `source`, its path must be portable, its id unique, and its excerpt must not
  // resemble a credential — the interpreter drops such drafts, and a packet that
  // carries one anyway was not produced by that interpreter.
  const ASSERTION_AUTHORITIES: ReadonlySet<string> = new Set(["source", "candidate", "unknown"]);
  const escalated = payload.assertions.filter(
    (assertion) =>
      !ASSERTION_AUTHORITIES.has(assertion.authority) ||
      (assertion.evidence_class !== "declared" && assertion.evidence_class !== "observed"),
  );
  checks.push(
    check(
      "assertion-authority",
      "invariant",
      "assertions_do_not_escalate_authority",
      escalated.length === 0,
      "no assertion claims authority above its source or an evidence class the interpreter cannot produce",
      { escalated_count: escalated.length },
    ),
  );
  const nonPortable = payload.assertions.filter(
    (assertion) =>
      assertion.source_path.startsWith("/") ||
      /^[A-Za-z]:[\\/]/.test(assertion.source_path) ||
      assertion.source_path.includes("\\"),
  );
  checks.push(
    check(
      "assertion-portable-paths",
      "invariant",
      "assertion_paths_are_repository_relative",
      nonPortable.length === 0,
      "every assertion cites a portable repository-relative path",
      { offending_count: nonPortable.length },
    ),
  );
  const assertionIds = new Set<string>();
  let duplicateAssertions = 0;
  for (const assertion of payload.assertions) {
    if (assertionIds.has(assertion.assertion_id)) duplicateAssertions++;
    assertionIds.add(assertion.assertion_id);
  }
  checks.push(
    check(
      "assertion-unique",
      "invariant",
      "assertion_ids_are_unique",
      duplicateAssertions === 0,
      "no assertion is emitted twice",
      { duplicate_count: duplicateAssertions },
    ),
  );
  const secretExcerpts = payload.assertions.filter(
    (assertion) => looksSecret(assertion.evidence_excerpt) || looksSecret(assertion.object),
  ).length;
  checks.push(
    check(
      "assertion-secret-free",
      "evidence",
      "assertion_excerpts_are_secret_free",
      secretExcerpts === 0,
      "no assertion excerpt or object resembles a credential",
      { offending_count: secretExcerpts },
    ),
  );

  // This producer observes containment and archive ancestry, and nothing else.
  // Every other relationship is the consumer's projection of a claim, so an edge
  // of another kind, or one reached heuristically, is an unsupported canonical
  // relationship and refused.
  const OBSERVED_EDGE_TYPES: ReadonlySet<string> = new Set(["CONTAINS", "DERIVED_FROM"]);
  // An edge's confidence is the confidence of the record it connects (a CONTAINS
  // edge borrows its artifact's classification), so the derivation method is not
  // a statement about the edge; its type and its evidence are.
  const unsupportedEdges = payload.relationships.filter(
    (edge) =>
      !OBSERVED_EDGE_TYPES.has(edge.edge_type) ||
      edge.confidence.derivation_method === "model-assisted" ||
      edge.evidence_refs.length === 0,
  );
  checks.push(
    check(
      "relationship-support",
      "evidence",
      "relationships_are_observed_with_evidence",
      unsupportedEdges.length === 0,
      "every relationship is an observed containment or ancestry edge with evidence",
      { unsupported_count: unsupportedEdges.length },
    ),
  );
  const promotedOwners = payload.repositories.filter(
    (repository) => repository.owner_ids.length > 0,
  ).length;
  checks.push(
    check(
      "ownership-not-promoted",
      "invariant",
      "owner_ids_are_never_promoted",
      promotedOwners === 0,
      "no ownership is promoted into owner_ids; declared ownership stays declared evidence",
      { promoted_count: promotedOwners },
    ),
  );
  const admissionClaims = payload.evidence.filter(
    (record) =>
      record.field === "semantic_binding.verification" &&
      (typeof record.value !== "object" ||
        record.value === null ||
        Array.isArray(record.value) ||
        record.value instanceof CanonicalFloat ||
        (record.value as Record<string, CanonicalValue>).admission_granted_by_verification !==
          false),
  );
  checks.push(
    check(
      "semantic-admission",
      "invariant",
      "verification_grants_no_admission",
      admissionClaims.length === 0,
      "a verified Foundation digest never claims semantic admission",
      { offending_count: admissionClaims.length },
    ),
  );

  const evidenceIds = new Set(payload.evidence.map((e) => e.evidence_id));
  const danglingEvidence: string[] = [];
  const collect = (refs: string[]): void => {
    for (const ref of refs) if (!evidenceIds.has(ref)) danglingEvidence.push(ref);
  };
  payload.artifacts.forEach((a) => {
    collect(a.evidence_refs);
  });
  payload.repositories.forEach((r) => {
    collect(r.evidence_refs);
  });
  payload.capabilities.forEach((c) => {
    collect(c.evidence_refs);
  });
  payload.relationships.forEach((e) => {
    collect(e.evidence_refs);
  });
  checks.push(
    check(
      "evidence-resolves",
      "evidence",
      "evidence_refs_resolve",
      danglingEvidence.length === 0,
      "every evidence reference resolves to an emitted evidence record",
      { dangling_count: danglingEvidence.length },
    ),
  );

  const preservedUnknowns = payload.artifacts.filter((a) => a.content_hash === UNKNOWN).length;
  const declaredUnknowns = payload.diagnostics
    .filter((d) => d.code === "content-hash-unavailable")
    .reduce((total, d) => total + Number(d.details?.artifact_count ?? 0), 0);
  checks.push(
    check(
      "unknowns-preserved",
      "evidence",
      "unknowns_are_explicit",
      preservedUnknowns === declaredUnknowns,
      "explicit Unknown content hashes are reported as diagnostics",
      { unknown_artifacts: preservedUnknowns },
    ),
  );

  const artifactIds = new Set(payload.artifacts.map((a) => a.artifact_id));
  const missingArtifacts = payload.repositories
    .flatMap((r) => r.artifact_ids)
    .filter((id) => !artifactIds.has(id));
  checks.push(
    check(
      "artifact-cross-reference",
      "cross-reference",
      "repository_artifact_ids_resolve",
      missingArtifacts.length === 0,
      "every repository artifact reference resolves",
      { missing_count: missingArtifacts.length },
    ),
  );

  const repositoryIds = new Set(payload.repositories.map((r) => r.repository_id));
  const danglingEdges = payload.relationships.filter(
    (edge) =>
      !(repositoryIds.has(edge.source_id) || artifactIds.has(edge.source_id)) ||
      !(repositoryIds.has(edge.target_id) || artifactIds.has(edge.target_id)),
  );
  checks.push(
    check(
      "edge-cross-reference",
      "cross-reference",
      "relationship_endpoints_resolve",
      danglingEdges.length === 0,
      "every relationship endpoint resolves to an emitted record",
      { dangling_count: danglingEdges.length },
    ),
  );

  // ADR-100 interpretation-coverage cross-checks. The domain appears exactly
  // when the interpretation profile does; its family set must name exactly the
  // extractors the profile consulted; each family's counts must be internally
  // consistent; and the tracked-tree binding must be well-formed.
  const coverage = packet.interpretation_coverage;
  const hasCoverage = coverage !== undefined;
  const hasProfile = packet.interpretation_profile !== undefined;
  const profileExtractorIds = sortStrings(
    Object.keys(packet.interpretation_profile?.extractor_versions ?? {}),
  );
  const coverageFamilies = coverage?.families ?? [];
  const coverageExtractorIds = sortStrings(
    coverageFamilies.flatMap((family) => family.extractor_ids),
  );
  // The contract family mapping applied to the consulted extractors: each
  // family must carry exactly its members, so a renamed family or an extractor
  // moved between families fails even when the flattened ids still agree.
  const expectedExtractorIdsByFamily = new Map<string, string[]>();
  for (const extractorId of profileExtractorIds) {
    const familyId = interpretationFamilyOf(extractorId);
    expectedExtractorIdsByFamily.set(familyId, [
      ...(expectedExtractorIdsByFamily.get(familyId) ?? []),
      extractorId,
    ]);
  }
  const expectedFamilyMapping = sortStrings(expectedExtractorIdsByFamily.keys()).map((familyId) => [
    familyId,
    sortStrings(expectedExtractorIdsByFamily.get(familyId) ?? []),
  ]);
  const coverageFamilyMapping = [...coverageFamilies]
    .map((family) => [family.family_id, sortStrings(family.extractor_ids)] as const)
    .sort((a, b) => compareCodePoints(a[0], b[0]));

  checks.push(
    check(
      "coverage-presence",
      "schema",
      "interpretation_coverage_matches_interpretation_profile_presence",
      hasProfile === hasCoverage,
      "interpretation coverage is present exactly when the interpretation profile is",
      { profile_present: hasProfile, coverage_present: hasCoverage },
    ),
  );
  checks.push(
    check(
      "coverage-family-set",
      "cross-reference",
      "coverage_families_name_exactly_the_consulted_extractors",
      coverage === undefined ||
        (coverage.schema === INTERPRETATION_COVERAGE_SCHEMA &&
          JSON.stringify(profileExtractorIds) === JSON.stringify(coverageExtractorIds) &&
          JSON.stringify(expectedFamilyMapping) === JSON.stringify(coverageFamilyMapping)),
      "interpretation coverage families name exactly the extractors the profile consulted, each under its contract family",
      {
        profile_extractor_count: profileExtractorIds.length,
        coverage_extractor_count: coverageExtractorIds.length,
        expected_family_count: expectedFamilyMapping.length,
        coverage_family_count: coverageFamilyMapping.length,
      },
    ),
  );

  const isCount = (value: unknown): boolean =>
    typeof value === "number" && Number.isInteger(value) && value >= 0;
  // ADR-106 part P: a receipt-bound family may also be partial because tracked
  // paths it claims were not interpreted; exactly one reconciliation
  // diagnostic per such family, with a positive denied count, explains it.
  const packetDiagnostics = packet.payload?.diagnostics ?? [];
  const receiptBindingRecorded = packetDiagnostics.some((d) => d.code === BOUND_DIAGNOSTIC_CODE);
  const reconciledDenied = new Map<string, number[]>();
  for (const diagnostic of packetDiagnostics) {
    if (diagnostic.code !== COVERAGE_RECONCILED_CODE) continue;
    const details = (diagnostic.details ?? {}) as Record<string, unknown>;
    const familyId = typeof details.family_id === "string" ? details.family_id : "";
    const counts = [
      details.not_observed_count,
      details.unparsed_count,
      details.unsupported_grammar_count,
    ];
    const denied = counts.every(isCount)
      ? (counts as number[]).reduce((sum, count) => sum + count, 0)
      : -1;
    reconciledDenied.set(familyId, [...(reconciledDenied.get(familyId) ?? []), denied]);
  }
  const orphanReconciliations = [...reconciledDenied.keys()].filter(
    (familyId) => !coverageFamilies.some((family) => family.family_id === familyId),
  );
  const inconsistentFamilies = coverageFamilies.filter((family) => {
    const reconciledEntries = reconciledDenied.get(family.family_id) ?? [];
    if (reconciledEntries.length > 1) return true;
    const reconciledCount = reconciledEntries[0];
    if (reconciledCount !== undefined && (!receiptBindingRecorded || reconciledCount <= 0))
      return true;
    const denied = reconciledCount ?? 0;
    const counts = [
      family.files_claimed,
      family.assertion_count,
      family.files_skipped.secret_path,
      family.files_skipped.over_size_limit,
      family.files_skipped.unsupported_encoding,
      family.files_skipped.not_regular_file,
      family.files_skipped.unreadable,
    ];
    if (!counts.every(isCount)) return true;
    const skippedTotal =
      family.files_skipped.secret_path +
      family.files_skipped.over_size_limit +
      family.files_skipped.unsupported_encoding +
      family.files_skipped.not_regular_file +
      family.files_skipped.unreadable;
    const read = family.files_claimed - skippedTotal;
    const expectedConsulted = read > 0;
    const expectedStatus: RepositoryModelCoverageScopeStatus = !expectedConsulted
      ? "not_consulted"
      : skippedTotal > 0 || denied > 0
        ? "partial"
        : "complete";
    return (
      family.consulted !== expectedConsulted ||
      family.scope_status !== expectedStatus ||
      skippedTotal > family.files_claimed
    );
  });
  checks.push(
    check(
      "coverage-family-consistency",
      "invariant",
      "coverage_family_counts_are_self_consistent",
      inconsistentFamilies.length + orphanReconciliations.length === 0,
      "every coverage family's consulted flag, skip counts and scope status are consistent",
      { inconsistent_family_count: inconsistentFamilies.length + orphanReconciliations.length },
    ),
  );

  // Family assertion counts are recomputed from the payload under the same
  // contract mapping, so a packet cannot report counts its assertions disagree with.
  const payloadAssertionCountByFamily = new Map<string, number>();
  for (const assertion of packet.payload?.assertions ?? []) {
    const familyId = interpretationFamilyOf(assertion.extractor_id);
    payloadAssertionCountByFamily.set(
      familyId,
      (payloadAssertionCountByFamily.get(familyId) ?? 0) + 1,
    );
  }
  const coverageFamilyIds = new Set(coverageFamilies.map((family) => family.family_id));
  const miscountedFamilies = coverageFamilies.filter(
    (family) =>
      family.assertion_count !== (payloadAssertionCountByFamily.get(family.family_id) ?? 0),
  );
  const uncoveredAssertionFamilies = sortStrings(
    [...payloadAssertionCountByFamily.keys()].filter(
      (familyId) => !coverageFamilyIds.has(familyId),
    ),
  );
  checks.push(
    check(
      "coverage-assertion-counts",
      "cross-reference",
      "coverage_assertion_counts_match_payload_assertions",
      coverage === undefined ||
        (miscountedFamilies.length === 0 && uncoveredAssertionFamilies.length === 0),
      "every coverage family's assertion count equals the payload assertions its extractors produced",
      {
        miscounted_family_count: coverage === undefined ? 0 : miscountedFamilies.length,
        uncovered_assertion_families: coverage === undefined ? [] : uncoveredAssertionFamilies,
      },
    ),
  );

  const trackedTree = coverage?.tracked_tree;
  const trackedReceipt = coverage?.tracked_coverage_receipt;
  const treeBound = trackedTree !== undefined;
  const receiptBound = trackedReceipt !== undefined;
  const treeOidWellFormed =
    trackedTree === undefined ||
    (trackedTree.object_format === "sha1" && /^[0-9a-f]{40}$/.test(trackedTree.tree_oid)) ||
    (trackedTree.object_format === "sha256" && /^[0-9a-f]{64}$/.test(trackedTree.tree_oid));
  const receiptWellFormed =
    trackedReceipt === undefined ||
    (trackedReceipt.schema === TRACKED_COVERAGE_SCHEMA &&
      /^[0-9a-f]{64}$/.test(trackedReceipt.sha256));
  checks.push(
    check(
      "coverage-tree-binding",
      "evidence",
      "coverage_tree_binding_is_structurally_sound",
      treeBound === receiptBound && treeOidWellFormed && receiptWellFormed,
      "the tracked tree and tracked-coverage receipt reference are bound together and well-formed",
      { tree_bound: treeBound, receipt_bound: receiptBound },
    ),
  );

  const failed = checks.filter((c) => c.status !== "passed");
  return { status: failed.length === 0 ? "passed" : "failed", checks };
}

function buildReceipt(
  packet: RepositoryModelPacket,
  result: RepositoryModelValidationResult,
  producerVersion: string,
  generatedAt: string,
): RepositoryModelValidationReceipt {
  const byClass = (
    checkClass: RepositoryModelValidationCheck["check_class"],
  ): RepositoryModelValidationCheck[] => result.checks.filter((c) => c.check_class === checkClass);
  const view = {
    packet_type: RECEIPT_PACKET_TYPE,
    packet_version: RECEIPT_PACKET_VERSION,
    subject_packet_id: packet.packet_id,
    subject_semantic_hash: packet.semantic_hash,
    validator: { name: REPOSITORY_MODEL_PRODUCER_NAME, version: producerVersion },
    status: result.status,
    schema_results: byClass("schema"),
    invariant_results: byClass("invariant"),
    evidence_results: byClass("evidence"),
    cross_reference_results: byClass("cross-reference"),
  };
  const digest = semanticHash(view);
  return {
    ...view,
    receipt_id: `receipt:${digest.slice(SHA_PREFIX.length)}`,
    created_at: generatedAt,
    semantic_hash: digest,
  };
}

// ───────────────────────────── emitter ─────────────────────────────

function writeCanonicalFile(
  absolutePath: string,
  value: unknown,
): { content_hash: string; size_bytes: number } {
  // The consumer reads canonical JSON with a single trailing newline.
  const content = Buffer.from(`${canonicalJson(value)}\n`, "utf8");
  fs.mkdirSync(path.dirname(absolutePath), { recursive: true });
  fs.writeFileSync(absolutePath, content);
  return { content_hash: artifactHash(content), size_bytes: content.length };
}

/**
 * Write a validated packet as a canonical packet-bundle directory:
 * `packet.json`, `receipts/validation-receipt.json`, and a hash-bound `manifest.json`.
 * Refuses to emit a packet that fails producer-side validation.
 */
export function emitRepositoryModelBundle(
  packet: RepositoryModelPacket,
  options: { outDir: string; producerVersion?: string; generatedAt?: string },
): RepositoryModelEmitResult {
  const generatedAt = options.generatedAt ?? DEFAULT_GENERATED_AT;
  const producerVersion = options.producerVersion ?? packet.producer.version;
  const result = validateRepositoryModelPacket(packet);
  if (result.status !== "passed") {
    const failures = result.checks
      .filter((c) => c.status !== "passed")
      .map((c) => `${c.check_id}: ${c.message}`);
    throw new Error(
      `repository-model: refusing to emit a packet that failed producer validation:\n  - ${failures.join("\n  - ")}`,
    );
  }

  const bundleRoot = path.resolve(options.outDir);
  if (fs.existsSync(bundleRoot) && fs.readdirSync(bundleRoot).length > 0) {
    throw new Error(
      `repository-model: packet bundles are immutable; refusing to write into a non-empty directory: ${bundleRoot}`,
    );
  }
  fs.mkdirSync(bundleRoot, { recursive: true });

  const receipt = buildReceipt(packet, result, producerVersion, generatedAt);
  const packetPath = path.join(bundleRoot, PACKET_RELATIVE_PATH);
  const receiptPath = path.join(bundleRoot, RECEIPT_RELATIVE_PATH);
  // Stamped from the validation that just passed, and pointing at the receipt
  // written beside it.
  const packetFile = writeCanonicalFile(packetPath, {
    ...packet,
    validation: { status: result.status, receipt_ref: RECEIPT_RELATIVE_PATH },
  });
  const receiptFile = writeCanonicalFile(receiptPath, receipt);

  const files = [
    { path: PACKET_RELATIVE_PATH, media_type: JSON_MEDIA_TYPE, ...packetFile },
    { path: RECEIPT_RELATIVE_PATH, media_type: JSON_MEDIA_TYPE, ...receiptFile },
  ].sort((a, b) => compareCodePoints(a.path, b.path));

  const manifestPath = path.join(bundleRoot, MANIFEST_RELATIVE_PATH);
  writeCanonicalFile(manifestPath, {
    manifest_version: MANIFEST_VERSION,
    packet_id: packet.packet_id,
    packet_type: packet.packet_type,
    packet_version: packet.packet_version,
    semantic_hash: packet.semantic_hash,
    // The consumer recomputes this over the file entries alone.
    artifact_hash: semanticHash(files),
    files,
    created_at: generatedAt,
  });

  return {
    bundleRoot,
    packetPath,
    receiptPath,
    manifestPath,
    packetId: packet.packet_id,
    semanticHash: packet.semantic_hash,
    files,
  };
}

// ───────────────────────────── observation entrypoint ─────────────────────────────

/**
 * The compatibility policy for authority-bound observation (ADR-082).
 *
 * Observation without a request for authority keeps today's behavior: whatever
 * the binding is, it is reported, never fatal. A request is either supplying a
 * Foundation checkout (verification was asked for, so a failed verification is a
 * refusal) or `requireSemanticBinding` (nothing short of a verified v2 binding is
 * acceptable). Messages carry no absolute path.
 */
function assertSemanticBindingPolicy(
  binding: SemanticBindingObservation,
  input: RepositoryModelObservationInput,
): void {
  const reasons = binding.conflicts.map((item) => `${item.code}: ${item.message}`);
  if (
    input.semanticsRoot !== undefined &&
    binding.status === "bound" &&
    binding.verification.status !== "verified"
  ) {
    throw new Error(
      `repository-model: Semantic Foundation verification failed:\n  - ${reasons.join("\n  - ")}`,
    );
  }
  if (!input.requireSemanticBinding) return;
  if (binding.status !== "bound") {
    throw new Error(
      `repository-model: an authority-bound observation requires an l9.meta-authority/v2 binding; ${binding.bindingPath} is ${binding.status}` +
        (reasons.length ? `:\n  - ${reasons.join("\n  - ")}` : ""),
    );
  }
  if (input.semanticsRoot === undefined) {
    throw new Error(
      "repository-model: an authority-bound observation requires a Semantic Foundation checkout (semanticsRoot); none was supplied",
    );
  }
  if (reasons.length) {
    throw new Error(
      `repository-model: the Semantic Foundation binding has conflicts:\n  - ${reasons.join("\n  - ")}`,
    );
  }
}

// ───────────────────────────── receipt binding (ADR-106) ─────────────────────────────

const ZERO_DIGEST = /^0+$/;
const LOWER_HEX_64 = /^[0-9a-f]{64}$/;
const OBJECT_ID_BY_FORMAT: Record<"sha1" | "sha256", RegExp> = {
  sha1: /^[0-9a-f]{40}$/,
  sha256: /^[0-9a-f]{64}$/,
};
const BOUND_DIAGNOSTIC_CODE = "tracked-coverage-receipt-bound";

/** Why a receipt digest cannot bind anything, or undefined when it is well formed. */
function receiptDigestProblem(digest: unknown): string | undefined {
  if (typeof digest !== "string" || !LOWER_HEX_64.test(digest)) {
    return `the receipt digest ${JSON.stringify(digest)} is not 64 lowercase hex characters`;
  }
  if (ZERO_DIGEST.test(digest)) return "the receipt digest is all zeros and names no bytes";
  return undefined;
}

function receiptSha256(bytes: Uint8Array): string {
  return crypto.createHash("sha256").update(bytes).digest("hex");
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/**
 * Check receipt bytes against what a packet claims, without Git: digest, JSON,
 * schema, policy, closure, snapshot shape, repository and revision. Returns the
 * binding, or every diagnostic that refuses it.
 */
function parseTrackedCoverageReceipt(
  bytes: Uint8Array,
  claim: { repositoryName: string; sourceRevision: string },
): {
  binding?: ReceiptBindingClaim;
  diagnostics: RepositoryModelReceiptBindingDiagnostic[];
} {
  const diagnostics: RepositoryModelReceiptBindingDiagnostic[] = [];
  const refuse = (code: string, message: string) => diagnostics.push({ code, message });
  let receipt: unknown;
  try {
    receipt = JSON.parse(Buffer.from(bytes).toString("utf8"));
  } catch (error) {
    refuse(
      "tracked-coverage-receipt-unparseable",
      `the receipt bytes are not JSON (${error instanceof Error ? error.message : String(error)})`,
    );
    return { diagnostics };
  }
  if (!isPlainObject(receipt)) {
    refuse("tracked-coverage-receipt-unparseable", "the receipt is not a JSON object");
    return { diagnostics };
  }
  if (receipt.schema !== TRACKED_COVERAGE_SCHEMA) {
    refuse(
      "tracked-coverage-receipt-schema-mismatch",
      `the receipt schema is ${JSON.stringify(receipt.schema)}, not ${TRACKED_COVERAGE_SCHEMA}`,
    );
  }
  if (receipt.policy_contract !== TRACKED_POLICY_SCHEMA) {
    refuse(
      "tracked-coverage-receipt-schema-mismatch",
      `the receipt policy contract is ${JSON.stringify(receipt.policy_contract)}, not ${TRACKED_POLICY_SCHEMA}`,
    );
  }
  if (receipt.closure !== "exact_set_verified") {
    refuse(
      "tracked-coverage-receipt-closure-not-exact",
      `the receipt closure is ${JSON.stringify(receipt.closure)}, not exact_set_verified`,
    );
  }
  const snapshot = receipt.snapshot;
  const format = isPlainObject(snapshot) ? snapshot.object_format : undefined;
  const objectFormat = format === "sha1" || format === "sha256" ? format : undefined;
  const oidPattern = objectFormat !== undefined ? OBJECT_ID_BY_FORMAT[objectFormat] : undefined;
  const revision = isPlainObject(snapshot) ? snapshot.revision : undefined;
  const treeOid = isPlainObject(snapshot) ? snapshot.tree_oid : undefined;
  if (
    oidPattern === undefined ||
    typeof revision !== "string" ||
    !oidPattern.test(revision) ||
    typeof treeOid !== "string" ||
    !oidPattern.test(treeOid)
  ) {
    refuse(
      "tracked-coverage-receipt-snapshot-malformed",
      "the receipt snapshot does not carry a revision and tree id in a declared sha1 or sha256 object format",
    );
  }
  if (receipt.repository_id !== claim.repositoryName) {
    refuse(
      "tracked-coverage-receipt-repository-mismatch",
      `the receipt describes repository ${JSON.stringify(receipt.repository_id)}, not ${JSON.stringify(claim.repositoryName)}`,
    );
  }
  if (typeof revision === "string" && `git:${revision}` !== claim.sourceRevision) {
    refuse(
      "tracked-coverage-receipt-revision-mismatch",
      `the receipt describes revision git:${revision}, not ${claim.sourceRevision}`,
    );
  }
  if (diagnostics.length > 0 || objectFormat === undefined) return { diagnostics };
  return {
    binding: {
      schema: TRACKED_COVERAGE_SCHEMA,
      receipt_sha256: receiptSha256(bytes),
      repository_id: claim.repositoryName,
      source_revision: claim.sourceRevision,
      tree_oid: treeOid as string,
      object_format: objectFormat,
    },
    diagnostics,
  };
}

/** The tracked leaf paths a receipt enumerates; empty when its entries are unreadable. */
function trackedReceiptPaths(bytes: Uint8Array): Set<string> {
  const paths = new Set<string>();
  try {
    const receipt: unknown = JSON.parse(Buffer.from(bytes).toString("utf8"));
    const entries = isPlainObject(receipt) ? receipt.entries : undefined;
    if (!Array.isArray(entries)) return paths;
    for (const entry of entries) {
      if (isPlainObject(entry) && typeof entry.path === "string") paths.add(entry.path);
    }
  } catch {
    // Unparseable bytes were already refused by the caller's receipt parse.
  }
  return paths;
}

function receiptRefusal(diagnostics: RepositoryModelReceiptBindingDiagnostic[]): Error {
  const [first, ...rest] = diagnostics;
  const lines = [first, ...rest].map((d) => `${d?.code}: ${d?.message}`);
  return new Error(
    `repository-model: ${lines[0]}; the receipt is not bound${rest.length ? `\n  - ${lines.slice(1).join("\n  - ")}` : ""}`,
  );
}

/** The receipt's snapshot must be the claimed revision as the object database reads it. */
function assertReceiptMatchesRevision(
  binding: ReceiptBindingClaim,
  revision: MaterializedGitRevision | undefined,
): void {
  const diagnostics: RepositoryModelReceiptBindingDiagnostic[] = [];
  if (revision === undefined) {
    diagnostics.push({
      code: "tracked-coverage-receipt-revision-unobservable",
      message: "the claimed revision was not read from the object database",
    });
  } else {
    if (`git:${revision.revision}` !== binding.source_revision) {
      diagnostics.push({
        code: "tracked-coverage-receipt-revision-mismatch",
        message: `git rev-parse resolves the claimed revision to git:${revision.revision}, not ${binding.source_revision}`,
      });
    }
    if (revision.object_format !== binding.object_format) {
      diagnostics.push({
        code: "tracked-coverage-receipt-object-format-mismatch",
        message: `the repository stores ${revision.object_format} objects; the receipt claims ${binding.object_format}`,
      });
    }
    if (revision.tree_oid !== binding.tree_oid) {
      diagnostics.push({
        code: "tracked-coverage-receipt-tree-mismatch",
        message: `the claimed revision's tree is ${revision.tree_oid}; the receipt claims ${binding.tree_oid}`,
      });
    }
  }
  if (diagnostics.length > 0) throw receiptRefusal(diagnostics);
}

/**
 * Re-verify a packet's tracked-coverage receipt binding from the receipt bytes
 * alone (ADR-106): no Git, no repository, no network. The bytes must hash to the
 * digest the packet carries, describe the packet's repository and revision, and
 * name the packet's tracked tree; the packet must record the verified binding,
 * and every evidence entry and assertion must belong to that repository and
 * revision. Any mismatch is a named diagnostic and the status is `refused`.
 */
export function verifyRepositoryModelReceiptBinding(
  packet: RepositoryModelPacket,
  receiptBytes: Uint8Array,
): RepositoryModelReceiptBindingVerification {
  const diagnostics: RepositoryModelReceiptBindingDiagnostic[] = [];
  const refuse = (code: string, message: string) => diagnostics.push({ code, message });
  const coverage = packet.interpretation_coverage;
  const reference = coverage?.tracked_coverage_receipt;
  const tree = coverage?.tracked_tree;
  const repositoryId = packet.subject?.repository_id;
  const sourceRevision = packet.source_snapshot?.revision;
  if (reference === undefined || tree === undefined) {
    refuse(
      "tracked-coverage-receipt-unbound",
      "the packet references no tracked-coverage receipt and tracked tree",
    );
    return { status: "refused", diagnostics };
  }
  const digestProblem = receiptDigestProblem(reference.sha256);
  if (digestProblem !== undefined) refuse("tracked-coverage-receipt-digest-invalid", digestProblem);
  const actual = receiptSha256(receiptBytes);
  if (digestProblem === undefined && actual !== reference.sha256) {
    refuse(
      "tracked-coverage-receipt-digest-mismatch",
      `the receipt bytes hash to ${actual}; the packet binds ${reference.sha256}`,
    );
  }
  const repositoryName =
    typeof repositoryId === "string" && repositoryId.startsWith("repo:")
      ? repositoryId.slice("repo:".length)
      : "";
  const parsed = parseTrackedCoverageReceipt(receiptBytes, {
    repositoryName,
    sourceRevision: typeof sourceRevision === "string" ? sourceRevision : "",
  });
  diagnostics.push(...parsed.diagnostics);
  const binding: RepositoryModelTrackedCoverageReceiptBinding | undefined =
    parsed.binding === undefined
      ? undefined
      : { ...parsed.binding, tree_observation: BOUND_TREE_OBSERVATION };
  if (binding !== undefined) {
    if (binding.tree_oid !== tree.tree_oid) {
      refuse(
        "tracked-coverage-receipt-tree-mismatch",
        `the receipt names tree ${binding.tree_oid}; the packet binds ${tree.tree_oid}`,
      );
    }
    if (binding.object_format !== tree.object_format) {
      refuse(
        "tracked-coverage-receipt-object-format-mismatch",
        `the receipt names ${binding.object_format} objects; the packet binds ${tree.object_format}`,
      );
    }
    const recorded = (packet.payload?.diagnostics ?? []).filter(
      (diagnostic) => diagnostic.code === BOUND_DIAGNOSTIC_CODE,
    );
    const expected: Record<string, CanonicalValue> = {
      schema: binding.schema,
      receipt_sha256: binding.receipt_sha256,
      repository_id: binding.repository_id,
      source_revision: binding.source_revision,
      tree_oid: binding.tree_oid,
      object_format: binding.object_format,
      tree_observation: binding.tree_observation,
    };
    if (recorded.length !== 1 || canonicalJson(recorded[0]?.details) !== canonicalJson(expected)) {
      refuse(
        "tracked-coverage-receipt-binding-unrecorded",
        "the packet does not record exactly one tracked-coverage-receipt-bound diagnostic equal to the receipt's binding, observed from the object database",
      );
    }
  }
  // An entry that cites no revision does not cite the bound one (ADR-106 item 4).
  const foreignEvidence = (packet.payload?.evidence ?? []).filter(
    (entry) => entry.source_ref?.source_revision !== sourceRevision,
  );
  if (foreignEvidence.length > 0) {
    refuse(
      "tracked-coverage-evidence-revision-mismatch",
      `${foreignEvidence.length} evidence entr${foreignEvidence.length === 1 ? "y cites" : "ies cite"} no revision or a revision other than ${sourceRevision}`,
    );
  }
  const repositoryArtifacts = new Map(
    (packet.payload?.artifacts ?? [])
      .filter((artifact) => artifact.repository_id === repositoryId)
      .map((artifact) => [artifact.artifact_id, artifact] as const),
  );
  const ownedByRepository = (subjectId: string): boolean =>
    subjectId === repositoryId || repositoryArtifacts.has(subjectId);
  const unownedEvidence = (packet.payload?.evidence ?? []).filter(
    (entry) => !ownedByRepository(entry.subject_id),
  );
  if (unownedEvidence.length > 0) {
    refuse(
      "tracked-coverage-evidence-repository-mismatch",
      `${unownedEvidence.length} evidence entr${unownedEvidence.length === 1 ? "y names" : "ies name"} a subject outside ${repositoryId}`,
    );
  }
  const foreignAssertions = (packet.payload?.assertions ?? []).filter(
    (assertion) => !ownedByRepository(assertion.subject_id),
  );
  if (foreignAssertions.length > 0) {
    refuse(
      "tracked-coverage-assertion-repository-mismatch",
      `${foreignAssertions.length} assertion(s) name a subject outside ${repositoryId}`,
    );
  }
  // Artifacts and assertions bind to the verified revision through its tracked
  // population: every path they cite must be a leaf the receipt enumerates.
  if (binding !== undefined) {
    const tracked = trackedReceiptPaths(receiptBytes);
    const outside = new Set<string>();
    for (const artifact of packet.payload?.artifacts ?? []) {
      if (!tracked.has(artifact.source_path)) outside.add(artifact.source_path);
    }
    for (const assertion of packet.payload?.assertions ?? []) {
      if (!tracked.has(assertion.source_path)) outside.add(assertion.source_path);
    }
    if (outside.size > 0) {
      refuse(
        "tracked-coverage-path-outside-receipt",
        `${outside.size} artifact or assertion path(s) are not tracked leaves of the bound revision, e.g. ${JSON.stringify(sortStrings(outside)[0])}`,
      );
    }
  }
  if (diagnostics.length > 0) return { status: "refused", diagnostics };
  return { status: "verified", ...(binding !== undefined ? { binding } : {}), diagnostics };
}

/**
 * Tracked `.json` paths of a materialized revision whose bytes are UTF-8 but do
 * not parse as JSON (ADR-106 part P). A file the interpreter would refuse to
 * open (not a regular file, over its size limit, not UTF-8) is left to that
 * skip reason and is not reported here.
 */
function malformedJsonPaths(root: string, receiptPaths: readonly string[]): string[] {
  const malformed: string[] = [];
  const decoder = new TextDecoder("utf-8", { fatal: true });
  for (const receiptPath of receiptPaths) {
    if (!receiptPath.toLowerCase().endsWith(".json")) continue;
    const file = path.join(root, ...receiptPath.split("/"));
    // One descriptor, opened without following a symlink: the type and size
    // checks and the read all see the same file.
    let text: string;
    let fd: number | undefined;
    try {
      fd = fs.openSync(
        file,
        fs.constants.O_RDONLY | (fs.constants.O_NOFOLLOW ?? 0) | (fs.constants.O_NONBLOCK ?? 0),
      );
      const stat = fs.fstatSync(fd);
      if (!stat.isFile() || stat.size > DEFAULT_MAX_FILE_BYTES) continue;
      text = decoder.decode(fs.readFileSync(fd));
    } catch {
      continue;
    } finally {
      if (fd !== undefined) fs.closeSync(fd);
    }
    try {
      JSON.parse(text.charCodeAt(0) === 0xfeff ? text.slice(1) : text);
    } catch {
      malformed.push(receiptPath);
    }
  }
  return malformed;
}

/** A `git:<oid>` source revision: a full, lowercase commit object id (M-F2). */
const GIT_REVISION = /^git:([0-9a-f]{40}|[0-9a-f]{64})$/;

/**
 * The commit a source revision claims, when it claims one of the repository at
 * `root`: a `git:<oid>` revision observed at a Git work-tree top level. Any other
 * revision scheme, a root with no Git work tree at or above it, or a subdirectory
 * root keeps local-source behaviour (M-F2 spec, Trigger). A `git:` claim against a
 * root whose work tree Git cannot confirm is refused: it never falls back to a
 * working-tree walk.
 */
function claimedGitCommit(root: string, sourceRevision: string): string | undefined {
  const matched = GIT_REVISION.exec(sourceRevision);
  if (!matched) return undefined;
  const placement = gitWorkTreeRole(root);
  if (placement.role === "unverifiable") {
    throw new Error(
      `repository-model: revision-root-unverifiable: the claimed source revision ${sourceRevision} names a Git commit, but Git could not confirm the observed root's work tree (${placement.detail}); the packet is never built from the working tree instead`,
    );
  }
  return placement.role === "top-level" ? matched[1] : undefined;
}

/**
 * Write the claimed revision's tree into `dest` and return `dest`, so the
 * observation reads the revision, not the checkout (M-F2). The work tree's own
 * `.git` control entry is reproduced as an empty directory: every checkout has
 * one and the built-in `.git` omit rule counts it, so a clean checkout and its
 * revision tree report the same `paths-omitted` count.
 */
function materializeClaimedRevision(
  root: string,
  commit: string,
  dest: string,
  out: { revision?: MaterializedGitRevision } = {},
): string {
  try {
    out.revision = materializeGitRevision(root, commit, dest);
  } catch (error) {
    const detail = error instanceof Error ? error.message : String(error);
    // The first Git read resolves the claimed commit; its failure means the
    // repository does not hold it. Any later failure is an unreadable tree.
    const code = /^Git observation rev-parse failed/.test(detail)
      ? "revision-not-in-repository"
      : "revision-tree-unreadable";
    throw new Error(
      `repository-model: ${code}: the claimed source revision git:${commit} could not be read as a commit tree of the observed repository (${detail}); the packet is never built from the working tree instead`,
    );
  }
  fs.mkdirSync(path.join(dest, ".git"));
  return dest;
}

/**
 * Observe a repository with the existing inventory engine and build its Repository
 * Model Packet. The observation is read-only: inventory runs in dry-run mode and its
 * own manifests are written to a temporary directory that is removed afterwards, so
 * the observed repository is never mutated.
 *
 * When the source revision claims a commit of the observed repository
 * (`git:<oid>` at a work-tree top level), the packet is a function of that
 * revision alone (M-F2): its tree is materialized into the scratch directory and
 * observed there, so untracked, ignored or modified checkout files cannot reach
 * the packet. Otherwise the root is walked as before.
 */
export function observeRepositoryModel(
  input: RepositoryModelObservationInput,
): RepositoryModelPacket {
  // Receipt checks that need no Git run first, so a malformed or foreign receipt
  // is refused before any tree is read (ADR-106).
  let receiptClaim: ReceiptBindingClaim | undefined;
  if (input.trackedCoverageReceipt !== undefined) {
    if (input.trackedCoverage !== undefined) {
      throw new Error(
        "repository-model: tracked-coverage-binding-conflict: trackedCoverage and trackedCoverageReceipt are mutually exclusive; bind a receipt by its bytes only",
      );
    }
    if (input.interpret === false) {
      throw new Error(
        "repository-model: tracked-coverage-binding-requires-interpretation: the receipt binding is carried by the interpretation coverage domain (ADR-100), which an inventory-only packet does not have",
      );
    }
    const parsed = parseTrackedCoverageReceipt(input.trackedCoverageReceipt.bytes, {
      repositoryName: input.repositoryName,
      sourceRevision: input.sourceRevision,
    });
    if (parsed.binding === undefined) throw receiptRefusal(parsed.diagnostics);
    receiptClaim = parsed.binding;
  }
  const scratch = fs.mkdtempSync(path.join(os.tmpdir(), "l9-repository-model-"));
  try {
    const commit = claimedGitCommit(input.root, input.sourceRevision);
    if (receiptClaim !== undefined && commit === undefined) {
      throw new Error(
        `repository-model: tracked-coverage-receipt-revision-unobservable: a receipt binds only a git:<oid> revision observed at a Git work-tree top level; ${input.root} at ${input.sourceRevision} is not one, so the packet's bytes could not be proven to be that revision's`,
      );
    }
    const materialized: { revision?: MaterializedGitRevision } = {};
    const root =
      commit === undefined
        ? input.root
        : materializeClaimedRevision(input.root, commit, path.join(scratch, "tree"), materialized);
    // A bound packet observes only the claimed commit's tree in the object
    // database (ADR-106 part W). The working tree, index, untracked files and
    // submodule checkouts are never read, so the binding is recorded only once
    // that tree has been materialized and matched against the receipt.
    let receiptBinding: RepositoryModelTrackedCoverageReceiptBinding | undefined;
    if (receiptClaim !== undefined) {
      assertReceiptMatchesRevision(receiptClaim, materialized.revision);
      receiptBinding = { ...receiptClaim, tree_observation: BOUND_TREE_OBSERVATION };
    }
    // ADR-106 part P: the receipt's tracked leaves, and the tracked JSON files
    // of the claimed revision whose grammar does not parse, read from the
    // materialized tree (never the checkout).
    const trackedCoverageReconciliation:
      | RepositoryModelTrackedCoverageReconciliationInput
      | undefined =
      receiptBinding !== undefined && input.trackedCoverageReceipt !== undefined
        ? (() => {
            const receiptPaths = sortStrings(
              trackedReceiptPaths(input.trackedCoverageReceipt.bytes),
            );
            return { receiptPaths, malformedPaths: malformedJsonPaths(root, receiptPaths) };
          })()
        : undefined;
    const trackedCoverage: RepositoryModelBuildInput["trackedCoverage"] =
      receiptBinding !== undefined
        ? {
            tree_oid: receiptBinding.tree_oid,
            object_format: receiptBinding.object_format,
            receipt_sha256: receiptBinding.receipt_sha256,
          }
        : input.trackedCoverage;

    // Authority first: a refused binding should refuse before any tree is walked.
    const semanticBinding = observeSemanticBinding(root, {
      repositoryName: input.repositoryName,
      ...(input.semanticsRoot !== undefined ? { semanticsRoot: input.semanticsRoot } : {}),
    });
    assertSemanticBindingPolicy(semanticBinding, input);
    // A revision's tree holds only tracked files, and tracked files are never
    // ignored (ADR-078); the ignored set is consulted only for a working-tree walk.
    const gitIgnored = commit === undefined ? listGitIgnoredUntracked(root) : undefined;
    const inventory = inventoryTree({
      root,
      outDir: path.join(scratch, "inventory"),
      dryRun: true,
      injectHeaders: false,
      writeSidecars: false,
      folderSidecars: false,
      // Write-free observation: protected skill entrypoints are observed, not
      // hidden. They stay unwritable; nothing in this walk writes (ADR-085).
      purpose: "observe",
      sourceSystem: "local",
      // A packet describes only files the repository owns: what git ignores is omitted,
      // tracked files never are (ADR-078). A non-git target has no ignore semantics.
      ...(gitIgnored !== undefined ? { gitIgnored } : {}),
      now: input.generatedAt ?? DEFAULT_GENERATED_AT,
      ...(input.ignore !== undefined ? { ignore: input.ignore } : {}),
      ...(input.omitPatterns !== undefined ? { omitPatterns: input.omitPatterns } : {}),
      ...(input.omitFile !== undefined ? { omitFile: input.omitFile } : {}),
      ...(input.hashMaxBytes !== undefined ? { hashMaxBytes: input.hashMaxBytes } : {}),
    });
    const interpretation =
      input.interpret === false
        ? undefined
        : interpretRepository({
            root,
            subjectId: `repo:${input.repositoryName}`,
            inventory,
            extractors: defaultExtractors(),
          });
    return buildRepositoryModelPacket({
      inventory,
      ...(interpretation ? { interpretation } : {}),
      repositoryName: input.repositoryName,
      sourceRevision: input.sourceRevision,
      producerVersion: input.producerVersion,
      semanticBinding,
      ...(trackedCoverage !== undefined ? { trackedCoverage } : {}),
      ...(receiptBinding !== undefined ? { trackedCoverageReceiptBinding: receiptBinding } : {}),
      ...(trackedCoverageReconciliation !== undefined ? { trackedCoverageReconciliation } : {}),
      ...(input.generatedAt !== undefined ? { generatedAt: input.generatedAt } : {}),
    });
  } finally {
    fs.rmSync(scratch, { recursive: true, force: true });
  }
}
