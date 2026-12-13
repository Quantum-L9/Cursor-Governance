// extractors/codeowners.ts — declared code ownership (R4, closes D-07; ADR-107).
//
// GitHub reads one CODEOWNERS file per repository, from `.github/`, the root or
// `docs/` (first found wins; docs: "About code owners"). Each rule line is a
// path pattern followed by one or more owners, and this extractor reports each
// pair exactly as written:
//
//   governance.code_review_owner   <pattern> -> <owner>      (declared)
//
// What it deliberately does not say: which rule wins for a path (GitHub applies
// the last matching rule), whether an owner exists or has write access, or that
// the repository is owned by anyone. Those are the consumer's to decide. The
// producer still never writes `owner_ids` (ADR-082): ownership stays a declared
// claim with line evidence.
//
// Only the three locations GitHub reads are matched, so a CODEOWNERS file inside
// a fixture tree (`tests/fixtures/.../CODEOWNERS`) is never read as this
// repository's ownership.
import type { AssertionDraft, Extractor, ExtractorFileInput } from "../interpretation";
import { declared, toLines } from "./common";

const CODEOWNERS_PATHS = new Set([".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"]);

/** `@user`, `@org/team`, or an email address, as GitHub accepts them. */
const OWNER =
  /^(?:@[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})(?:\/[A-Za-z0-9._-]{1,100})?|[^@\s]+@[^@\s]+\.[^@\s]+)$/;

/** At most this many characters of a pattern are embedded in an object. */
const MAX_PATTERN_LENGTH = 256;

/**
 * Split one rule line into whitespace-separated fields. A backslash escapes the
 * next character, so `docs/my\ file.md` is one pattern; an unescaped `#` starts
 * a comment.
 */
function fields(line: string): string[] {
  const out: string[] = [];
  let current = "";
  let escaped = false;
  for (const char of line) {
    if (escaped) {
      current += char;
      escaped = false;
      continue;
    }
    if (char === "\\") {
      current += char;
      escaped = true;
      continue;
    }
    if (char === "#") break;
    if (char === " " || char === "\t") {
      if (current !== "") out.push(current);
      current = "";
      continue;
    }
    current += char;
  }
  if (current !== "") out.push(current);
  return out;
}

function codeownersAssertions(input: ExtractorFileInput): AssertionDraft[] {
  const lines = toLines(input.content);
  const drafts: AssertionDraft[] = [];
  let unassigned = 0;
  let unrecognized = 0;
  for (let index = 0; index < lines.length; index++) {
    const parts = fields(lines[index]);
    if (parts.length === 0) continue;
    const [pattern, ...owners] = parts;
    if (pattern.length > MAX_PATTERN_LENGTH || pattern.includes("->")) {
      unrecognized++;
      continue;
    }
    // A pattern with no owners declares the path unowned; it names no owner.
    if (owners.length === 0) {
      unassigned++;
      continue;
    }
    for (const owner of owners) {
      if (!OWNER.test(owner)) {
        unrecognized++;
        continue;
      }
      drafts.push(
        declared("governance.code_review_owner", `${pattern} -> ${owner}`, index, lines[index]),
      );
    }
  }
  if (unassigned > 0) {
    input.report?.({
      code: "codeowners.pattern_without_owner",
      severity: "info",
      message: `${unassigned} rule(s) name a pattern with no owner and declare those paths unowned`,
    });
  }
  if (unrecognized > 0) {
    input.report?.({
      code: "codeowners.entry_unrecognized",
      severity: "info",
      message: `${unrecognized} owner or pattern entr(ies) are not a recognized form and were not claimed`,
    });
  }
  return drafts;
}

export const codeownersExtractor: Extractor = {
  id: "codeowners/v1",
  version: "1.0.0",
  // CODEOWNERS declares ownership of the repository's paths, not of itself.
  subjectScope: "repository",
  matches(sourcePath) {
    return CODEOWNERS_PATHS.has(sourcePath);
  },
  extract(input) {
    return codeownersAssertions(input);
  },
};
