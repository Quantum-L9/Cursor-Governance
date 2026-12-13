// extractors/structured.ts — extractors over machine-readable declarations.
//
// These read manifests, service specs, and contract files. They report the
// fields those files state, and nothing else: no normalization of a package
// name into a service name, no merging of two action lists, no judgement about
// whether a declared dependency is actually used.
import * as posix from "node:path/posix";
import { AssertionDraft, Extractor, ExtractorFileInput } from "../interpretation";
import {
  basenameIs,
  declared,
  isGitHubRepository,
  keyValue,
  spanRange,
  stripComment,
  stripYamlComment,
  toLines,
  unquote,
} from "./common";

// ───────────────────────────── manifest/v1 ─────────────────────────────

/** Dependency names worth reporting as a framework or server declaration. */
const FRAMEWORK_DEPENDENCIES = new Set([
  "fastapi",
  "django",
  "flask",
  "starlette",
  "express",
  "next",
  "nestjs",
  "axum",
  "actix-web",
  "rocket",
]);
const SERVER_DEPENDENCIES = new Set(["uvicorn", "gunicorn", "hypercorn", "daphne", "waitress"]);

/** One `package.dependency` claim plus the framework/server reading of its name. */
function dependencyDrafts(
  name: string,
  index: number,
  line: string,
  servers: boolean,
): AssertionDraft[] {
  const drafts = [declared("package.dependency", name, index, line, "medium")];
  if (FRAMEWORK_DEPENDENCIES.has(name))
    drafts.push(declared("package.framework", name, index, line));
  // Cargo never read the server vocabulary (it names Python servers).
  if (servers && SERVER_DEPENDENCIES.has(name))
    drafts.push(declared("package.server", name, index, line));
  return drafts;
}

/**
 * The GitHub repository and ref a dependency specifier fetches from (manifest
 * 1.5.0, ADR-107), or null when the specifier names no GitHub source.
 *
 * Read forms, exactly as written (no ref is resolved or normalized):
 * - PEP 508 direct references `git+https://github.com/<o>/<r>[.git][@<ref>]`
 *   and `git+ssh://git@github.com/<o>/<r>[.git][@<ref>]` (pip VCS support);
 * - npm `github:<o>/<r>[#<ref>]`, `git+https://github.com/<o>/<r>.git[#<ref>]`,
 *   `git+ssh://git@github.com/<o>/<r>.git[#<ref>]` and the bare `<o>/<r>[#<ref>]`
 *   GitHub shorthand (npm only).
 */
function githubSource(
  specifier: string,
  npm: boolean,
): { repository: string; ref: string | null } | null {
  const value = specifier.trim();
  const match = npm
    ? /^(?:github:|git\+https:\/\/github\.com\/|git\+ssh:\/\/git@github\.com[/:])?([^/#\s@:]+)\/([^/#\s@:]+?)(?:\.git)?(?:#([^\s#]+))?$/.exec(
        value,
      )
    : /^git\+(?:https:\/\/|ssh:\/\/git@)github\.com[/:]([^/\s@]+)\/([^/\s@#]+?)(?:\.git)?(?:@([^\s#@]+))?(?:#\S*)?$/.exec(
        value,
      );
  if (!match) return null;
  const repository = `${match[1]}/${match[2]}`;
  if (!isGitHubRepository(repository)) return null;
  return { repository, ref: match[3] ?? null };
}

/**
 * `package.dependency_repository <name> -> <owner/repo>` and, when the specifier
 * states one, `package.dependency_ref <name> -> <owner/repo>@<ref>` (ADR-107).
 * Both are declared beside the `package.dependency` they qualify, on its line.
 */
function sourceDrafts(
  name: string,
  specifier: string,
  npm: boolean,
  index: number,
  line: string,
): AssertionDraft[] {
  const source = githubSource(specifier, npm);
  if (source === null) return [];
  const drafts = [
    declared("package.dependency_repository", `${name} -> ${source.repository}`, index, line),
  ];
  if (source.ref !== null)
    drafts.push(
      declared(
        "package.dependency_ref",
        `${name} -> ${source.repository}@${source.ref}`,
        index,
        line,
      ),
    );
  return drafts;
}

/** The direct-reference URL of a PEP 508 `name [extras] @ url [; marker]` string. */
function directReference(requirement: string): string | null {
  const match = /^[^@;]*?@\s*([^\s;]+)/.exec(requirement);
  return match ? match[1] : null;
}

/**
 * A TOML table header, or null when the line is not one.
 *
 * `[[name]]` (an array of tables) is a section change like `[name]`, but it never
 * names a dependency or package table: its keys describe one element of a list
 * (a `[[bin]]` target, a `[[tool.poetry.source]]` index), so `array` lets the
 * caller refuse to read them as declarations.
 */
function tomlHeader(bare: string): { name: string; array: boolean } | null {
  const arrayMatch = /^\[\[([^\]]+)\]\]$/.exec(bare);
  if (arrayMatch) return { name: arrayMatch[1].trim(), array: true };
  const tableMatch = /^\[([^\]]+)\]$/.exec(bare);
  if (tableMatch) return { name: tableMatch[1].trim(), array: false };
  return null;
}

/**
 * A `key = value` pair. The pattern matches only the fixed-structure prefix and
 * the value is taken by slice, so the cost is linear in the line length on any
 * input (a quantified tail before `$` backtracks quadratically on characters `.`
 * does not match).
 */
function tomlPair(bare: string): { key: string; rawValue: string } | null {
  const prefix = /^([A-Za-z0-9_.-]+)\s*=/.exec(bare);
  if (!prefix) return null;
  const rawValue = bare.slice(prefix[0].length).trim();
  if (rawValue === "") return null;
  return { key: prefix[1], rawValue };
}

/**
 * Poetry tables whose keys are dependency names.
 *
 * An exact set, not a suffix: `[project.optional-dependencies]` also ends in
 * "dependencies", but its keys are extras group names. Poetry dev groups are
 * kept as they were read before (DEC-RC-093).
 */
function isPoetryDependencyTable(name: string): boolean {
  return (
    name === "tool.poetry.dependencies" ||
    name === "tool.poetry.dev-dependencies" ||
    /^tool\.poetry\.group\.[^.]+\.dependencies$/.test(name)
  );
}

/**
 * A `"key" = value` or `'key' = value` pair with a single quoted key, or null.
 * Like tomlPair, the pattern matches only the fixed-structure prefix and the
 * value is taken by slice, so the cost stays linear in the line length.
 */
function tomlQuotedKeyPair(bare: string): { key: string; rawValue: string } | null {
  const prefix = /^(["'])([^"'\\]+)\1\s*=/.exec(bare);
  if (!prefix) return null;
  const rawValue = bare.slice(prefix[0].length).trim();
  if (rawValue === "") return null;
  return { key: prefix[2], rawValue };
}

/** True when a TOML value is a single-line quoted string (not a table, array or bare word). */
function isTomlString(rawValue: string): boolean {
  return /^(["'])[^"']*\1$/.test(rawValue);
}

/**
 * The index of the `}` closing the single-line inline table that opens at
 * `line[open]`, or -1 when it does not close on that line. Quoted strings are
 * stepped over so a brace inside one is not mistaken for the end; a nested
 * table or array inside it is refused (-1) rather than bounded by a guess.
 */
function inlineTableEnd(line: string, open: number): number {
  let quote = "";
  for (let cursor = open + 1; cursor < line.length; cursor++) {
    const character = line[cursor];
    if (quote !== "") {
      if (quote === '"' && character === "\\") cursor++;
      else if (character === quote) quote = "";
      continue;
    }
    if (character === '"' || character === "'") quote = character;
    else if (character === "}") return cursor;
    else if (character === "{" || character === "[") return -1;
  }
  return -1;
}

/**
 * Read a TOML array of strings that opens at `lines[startIndex]` offset `start`
 * (the character after `=`), across as many lines as it spans.
 *
 * Returns each string element with the line it appears on, and the index of the
 * line holding the closing `]`. Returns null when the value is not a plain array
 * of strings or is never closed: an array this reader cannot bound is reported as
 * nothing rather than as a guess.
 *
 * `skipInlineTables` admits single-line inline-table elements and skips them:
 * a PEP 735 dependency group may mix requirement strings with
 * `{ include-group = "..." }` tables, which name no distribution, and the
 * strings beside them must not be lost (D-19). An inline table that does not
 * close on its own line is still refused.
 */
function tomlStringArray(
  lines: string[],
  startIndex: number,
  start: number,
  skipInlineTables = false,
): { elements: { value: string; index: number }[]; endIndex: number } | null {
  const elements: { value: string; index: number }[] = [];
  let opened = false;
  for (let index = startIndex; index < lines.length; index++) {
    const line = lines[index];
    let position = index === startIndex ? start : 0;
    while (position < line.length) {
      const character = line[position];
      if (character === " " || character === "\t" || character === ",") {
        position++;
        continue;
      }
      if (character === "#") break;
      if (!opened) {
        if (character !== "[") return null;
        opened = true;
        position++;
        continue;
      }
      if (character === "]") return { elements, endIndex: index };
      if (character === "{" && skipInlineTables) {
        const close = inlineTableEnd(line, position);
        if (close < 0) return null;
        position = close + 1;
        continue;
      }
      if (character === '"' || character === "'") {
        // Triple-quoted strings are not requirement strings; refuse them.
        if (line.startsWith(character.repeat(3), position)) return null;
        let value = "";
        let cursor = position + 1;
        let closed = false;
        while (cursor < line.length) {
          const next = line[cursor];
          if (character === '"' && next === "\\" && cursor + 1 < line.length) {
            value += line[cursor + 1];
            cursor += 2;
            continue;
          }
          if (next === character) {
            closed = true;
            break;
          }
          value += next;
          cursor++;
        }
        // Single-line strings cannot continue onto the next line.
        if (!closed) return null;
        elements.push({ value, index });
        position = cursor + 1;
        continue;
      }
      // Anything else (a nested array, an inline table, a bare word) is not a
      // requirement list this reader understands.
      return null;
    }
  }
  return null;
}

/** The distribution name a PEP 508 requirement starts with, lower-cased; null when none. */
function requirementName(requirement: string): string | null {
  const match = /^\s*[A-Za-z0-9][A-Za-z0-9._-]*/.exec(requirement);
  if (!match) return null;
  // PEP 508 names end in a letter or digit; trailing separators are not part of
  // the name. Trimmed by index, not by an unanchored pattern, to stay linear.
  let name = match[0].trim();
  let end = name.length;
  while (end > 0 && ".-_".includes(name[end - 1])) end--;
  name = name.slice(0, end);
  return name === "" ? null : name.toLowerCase();
}

/**
 * True when a dependency specifier names a local path rather than a registry
 * package (S03, ADR-097): `file:`, `link:`, `workspace:`, or a relative /
 * absolute path. The specifier text is reported unchanged, never resolved.
 */
function isLocalSpecifier(value: string): boolean {
  return (
    /^(?:file|link|workspace):/.test(value) ||
    value.startsWith("./") ||
    value.startsWith("../") ||
    value.startsWith("/")
  );
}

/**
 * The path value of a single-line TOML inline path source
 * (`mypkg = { path = "../x", develop = true }`), or null when the value is not
 * one. A table this reader cannot bound is not a path source: the claim stays
 * on the current dependency path rather than being guessed.
 */
function tomlPathSourceValue(rawValue: string): string | null {
  const table = /^\{\s*[^}]*\bpath\s*=\s*(["'])(.*?)\1[^}]*\}$/.exec(rawValue);
  if (!table) return null;
  const value = table[2].trim();
  return value === "" ? null : value;
}

/** PEP 503 normalized distribution name: lower case, runs of `-`, `_`, `.` as one `-`. */
function normalizedDistributionName(name: string): string {
  return name.toLowerCase().replace(/[-_.]+/g, "-");
}

/** A `[tool.uv.sources]` entry this reader can bound, cited on the line that declares it. */
interface UvSource {
  kind: "path" | "workspace";
  /** The declared path for `kind: "path"`, unchanged; empty for a workspace member. */
  value: string;
  index: number;
}

/** True when a TOML inline table sets `workspace = true` (`{ workspace = true }`). */
function tomlWorkspaceSource(rawValue: string): boolean {
  return /^\{\s*[^}]*\bworkspace\s*=\s*true\b[^}]*\}$/.test(rawValue);
}

/**
 * The uv local sources a pyproject declares (D-19), keyed by normalized name.
 *
 * Read in a pass of its own because `[tool.uv.sources]` usually follows the
 * `[project]` table whose requirements it redirects. Two spellings are read:
 * inline tables under `[tool.uv.sources]` (`mypkg = { path = "../mypkg" }`,
 * `member = { workspace = true }`) and one sub-table per source
 * (`[tool.uv.sources.mypkg]` then `path = "../mypkg"`). A `git`, `url` or
 * `index` source is not a local path and is not recorded: its requirement stays
 * on the dependency path exactly as before. A table this reader cannot bound is
 * not a source.
 */
function uvLocalSources(lines: string[]): Map<string, UvSource> {
  const sources = new Map<string, UvSource>();
  let section = "";
  let arraySection = false;
  for (let index = 0; index < lines.length; index++) {
    const bare = stripComment(lines[index]).trim();
    const header = tomlHeader(bare);
    if (header) {
      section = header.name;
      arraySection = header.array;
      continue;
    }
    if (arraySection) continue;
    if (section === "tool.uv.sources") {
      const pair = tomlPair(bare) ?? tomlQuotedKeyPair(bare);
      if (!pair) continue;
      const name = normalizedDistributionName(pair.key);
      const path = tomlPathSourceValue(pair.rawValue);
      if (path !== null) sources.set(name, { kind: "path", value: path, index });
      else if (tomlWorkspaceSource(pair.rawValue))
        sources.set(name, { kind: "workspace", value: "", index });
      continue;
    }
    if (section.startsWith("tool.uv.sources.")) {
      const pair = tomlPair(bare);
      if (!pair) continue;
      const name = normalizedDistributionName(unquote(section.slice("tool.uv.sources.".length)));
      if (pair.key === "path" && isTomlString(pair.rawValue)) {
        const path = unquote(pair.rawValue).trim();
        if (path !== "") sources.set(name, { kind: "path", value: path, index });
      } else if (pair.key === "workspace" && pair.rawValue === "true") {
        sources.set(name, { kind: "workspace", value: "", index });
      }
    }
  }
  return sources;
}

/** True for a pyproject table whose keys are group names over PEP 508 arrays. */
function isRequirementGroupTable(name: string): boolean {
  return name === "project.optional-dependencies" || name === "dependency-groups";
}

function pyprojectAssertions(lines: string[], input: ExtractorFileInput): AssertionDraft[] {
  const drafts: AssertionDraft[] = [];
  const uvSources = uvLocalSources(lines);
  const reportedSources = new Set<string>();
  /**
   * D-19: a requirement whose name has a uv local source is the file's own
   * local path, not a registry dependency. A path source is a
   * `package.local_path` claim whose object is the declared path, cited on the
   * `[tool.uv.sources]` line that declares it. A workspace member names no path
   * this file states, so it is reported as a diagnostic rather than given an
   * invented one. Either way it never becomes `package.dependency`. Returns
   * false when the name has no uv local source.
   */
  const uvLocalSource = (name: string): boolean => {
    const key = normalizedDistributionName(name);
    const source = uvSources.get(key);
    if (!source) return false;
    if (reportedSources.has(key)) return true;
    reportedSources.add(key);
    if (source.kind === "path") {
      drafts.push(declared("package.local_path", source.value, source.index, lines[source.index]));
    } else {
      input.report?.({
        code: "manifest.uv_workspace_source_unresolved",
        severity: "info",
        message: `requirement ${name} is a uv workspace member (line ${source.index + 1}); its path is not declared in this file, so it is neither a local path claim nor a dependency`,
      });
    }
    return true;
  };
  let section = "";
  let arraySection = false;
  let sawPoetry = false;
  let sawBuildBackend = false;

  for (let index = 0; index < lines.length; index++) {
    const line = lines[index];
    const bare = stripComment(line).trim();
    const header = tomlHeader(bare);
    if (header) {
      section = header.name;
      arraySection = header.array;
      if (!arraySection && section === "tool.poetry") sawPoetry = true;
      continue;
    }
    // Keys of an array-of-tables element are never package or dependency fields.
    if (arraySection) continue;
    const scriptTable = section === "project.scripts" || section === "tool.poetry.scripts";
    // A command name is often not a bare TOML key (`"my-tool" = ...` is valid in
    // both script tables), so those tables also accept a quoted key.
    const pair = tomlPair(bare) ?? (scriptTable ? tomlQuotedKeyPair(bare) : null);
    if (!pair) continue;
    const { key, rawValue } = pair;
    const value = unquote(rawValue);

    if ((section === "tool.poetry" || section === "project") && key === "name") {
      drafts.push(declared("package.name", value, index, line));
      continue;
    }
    // S07 (ADR-102): the root package version and the PEP 621 Python floor are
    // what the manifest declares, cited on their key line; never normalized.
    if ((section === "tool.poetry" || section === "project") && key === "version") {
      if (isTomlString(rawValue)) drafts.push(declared("package.version", value, index, line));
      continue;
    }
    if (section === "project" && key === "requires-python") {
      if (isTomlString(rawValue))
        drafts.push(declared("package.python_constraint", value, index, line));
      continue;
    }
    // A console script is `name = "module:callable"`; the object keeps both as
    // written, `name=target`. A table value (Poetry's `{ callable = ... }`) is
    // not a single target string and is not guessed into one.
    if (scriptTable) {
      if (isTomlString(rawValue))
        drafts.push(declared("package.executable", `${key}=${value}`, index, line));
      continue;
    }
    if (section === "project" && key === "dependencies" && rawValue.startsWith("[")) {
      // PEP 621: an array of PEP 508 requirement strings, possibly multi-line.
      const equals = line.indexOf("=");
      const array = equals < 0 ? null : tomlStringArray(lines, index, equals + 1);
      if (!array) continue;
      for (const element of array.elements) {
        const name = requirementName(element.value);
        if (name && !uvLocalSource(name)) {
          drafts.push(...dependencyDrafts(name, element.index, lines[element.index], true));
          const url = directReference(element.value);
          if (url !== null)
            drafts.push(...sourceDrafts(name, url, false, element.index, lines[element.index]));
        }
      }
      index = array.endIndex;
      continue;
    }
    if (isRequirementGroupTable(section) && rawValue.startsWith("[")) {
      // Extras and dependency groups are not read as dependencies (DEC-RC-093);
      // only a requirement a uv local source redirects is reported here, so the
      // local path is never lost because it was declared in a group (D-19).
      // A PEP 735 group may also hold `{ include-group = ... }` tables.
      const equals = line.indexOf("=");
      const array =
        equals < 0
          ? null
          : tomlStringArray(lines, index, equals + 1, section === "dependency-groups");
      if (!array) continue;
      for (const element of array.elements) {
        const name = requirementName(element.value);
        if (name) uvLocalSource(name);
      }
      index = array.endIndex;
      continue;
    }
    if (section === "build-system" && key === "build-backend") {
      sawBuildBackend = true;
      // `poetry.core.masonry.api` names the packaging system in use.
      const system = value.split(".")[0];
      drafts.push(declared("package.build_backend", value, index, line));
      if (system) drafts.push(declared("package.packaging_system", system, index, line));
      continue;
    }
    if (isPoetryDependencyTable(section)) {
      if (key === "python") {
        drafts.push(declared("package.python_constraint", value, index, line));
        continue;
      }
      // S03 (ADR-097): a TOML path source is the file's own local path, not a
      // registry dependency. The path value is reported unchanged.
      const pathSource = tomlPathSourceValue(rawValue);
      if (pathSource !== null) {
        drafts.push(declared("package.local_path", pathSource, index, line));
        continue;
      }
      drafts.push(...dependencyDrafts(key.toLowerCase(), index, line, true));
    }
  }

  // `[tool.poetry]` alone is a packaging declaration even without a build-system.
  if (sawPoetry && !sawBuildBackend) {
    const index = lines.findIndex((line) => stripComment(line).trim() === "[tool.poetry]");
    if (index >= 0)
      drafts.push(declared("package.packaging_system", "poetry", index, lines[index]));
  }
  return drafts;
}

/** A JSON string token's value, decoded; the raw text when it does not decode. */
function decodeJsonString(raw: string): string {
  try {
    const decoded: unknown = JSON.parse(`"${raw}"`);
    return typeof decoded === "string" ? decoded : raw;
  } catch {
    return raw;
  }
}

/** Top-level package.json objects whose members are read (S07, ADR-102). */
const PACKAGE_JSON_MEMBER_OBJECTS = new Set([
  "dependencies",
  "bin",
  "scripts",
  "engines",
  "exports",
]);

interface JsonFrame {
  kind: "object" | "array";
  /**
   * For an object opened directly under a top-level key in
   * PACKAGE_JSON_MEMBER_OBJECTS, that key; null otherwise.
   */
  member: string | null;
  /** Object frames: the pending key and the line it was read on. */
  key: string | null;
  keyIndex: number;
  /** Object frames: true between a key and its `:`. */
  awaitingColon: boolean;
}

/**
 * The command name npm installs for a `bin` key (or, for a string `bin`, the
 * package name). Mirrors npm's normalizer (`@npmcli/package-json`
 * `normalizePackageBin`, npm 10): backslashes and colons become `/`, the key is
 * resolved under `/` so `..` cannot climb out, and only the final path segment
 * is kept, so `@acme/tool` installs `tool`. A key with no segment left (`.`,
 * `/`, `..`) installs nothing and npm drops it; so is it here (null).
 */
function installedBinName(key: string): string | null {
  const unixified = key.replace(/\\|:/g, "/");
  const secured = posix.join(".", posix.join("/", unixified));
  if (secured.startsWith("./")) return null;
  const base = posix.basename(secured);
  return base === "" || base === "." ? null : base;
}

/**
 * package.json read with a string-aware depth scan.
 *
 * `name`, `version`, and the string forms of `bin` and `exports` are read only
 * at depth 1 (the top-level object). Members are read only at depth 2 inside
 * the top-level `dependencies`, `bin`, `scripts`, `engines` and `exports`
 * objects, however the file is laid out: one key per line, inline objects, or
 * minified on a single line. Each claim cites the line its key is on. A
 * malformed file stops the scan where it stops being attributable — an
 * unterminated string or an unbalanced closer ends the read, keeping only
 * claims already made at a known depth.
 *
 * S07 (ADR-102) claims are what the manifest declares, never what it resolves
 * to, except that the name half of `package.executable` (`name=target`) is the
 * command npm installs: a string `bin` is named after the package and every
 * command name is reduced to its final path segment, so `@acme/tool` installs
 * `tool` (see installedBinName); the target stays as written. `package.export` is an export subpath (a string `exports`, or an
 * object of conditions only, is the root export "."), `package.script` is a
 * script name, and `package.engine` is `engine range`.
 */
function packageJsonAssertions(lines: string[]): AssertionDraft[] {
  const drafts: AssertionDraft[] = [];
  const stack: JsonFrame[] = [];
  let started = false;
  let packageName: string | null = null;
  let binString: { target: string; index: number } | null = null;
  const exported = new Set<string>();

  const exportSubpath = (subpath: string, index: number) => {
    if (exported.has(subpath)) return;
    exported.add(subpath);
    drafts.push(declared("package.export", subpath, index, lines[index]));
  };

  // A depth-2 key inside `exports`: a `.`-prefixed key is a subpath; any other
  // key is a condition (`import`, `require`, ...) of the root export ".".
  const memberKey = (frame: JsonFrame, key: string, index: number) => {
    if (stack.length === 2 && frame.member === "exports")
      exportSubpath(key.startsWith(".") ? key : ".", index);
  };

  const valueString = (frame: JsonFrame, value: string, valueIndex: number) => {
    if (frame.kind !== "object" || frame.key === null) return;
    const key = frame.key;
    const keyIndex = frame.keyIndex;
    if (stack.length === 1) {
      if (key === "name") {
        packageName = value;
        drafts.push(declared("package.name", value, keyIndex, lines[keyIndex]));
      }
      if (key === "version")
        drafts.push(declared("package.version", value, keyIndex, lines[keyIndex]));
      if (key === "bin") binString = { target: value, index: keyIndex };
      if (key === "exports") exportSubpath(".", keyIndex);
    } else if (stack.length === 2 && frame.member === "bin") {
      const command = installedBinName(key);
      if (command !== null)
        drafts.push(
          declared("package.executable", `${command}=${value}`, keyIndex, lines[keyIndex]),
        );
    } else if (stack.length === 2 && frame.member === "scripts") {
      drafts.push(declared("package.script", key, keyIndex, lines[keyIndex]));
    } else if (stack.length === 2 && frame.member === "engines") {
      drafts.push(declared("package.engine", `${key} ${value}`, keyIndex, lines[keyIndex]));
    } else if (stack.length === 2 && frame.member === "dependencies") {
      if (isLocalSpecifier(value)) {
        // S03 (ADR-097): the specifier names a local path. Cite a source range
        // that covers the distribution name and the specifier when both occur
        // in the file; the specifier text is reported unchanged, never resolved
        // into a sibling directory or a retargeted subject.
        drafts.push({
          predicate: "package.local_path",
          object: value,
          sourceRange: spanRange(keyIndex, valueIndex),
          evidenceExcerpt: lines[valueIndex],
          evidenceClass: "declared",
          authority: "source",
          confidence: "high",
        });
      } else {
        drafts.push(...dependencyDrafts(key.toLowerCase(), keyIndex, lines[keyIndex], true));
        drafts.push(...sourceDrafts(key.toLowerCase(), value, true, keyIndex, lines[keyIndex]));
      }
    }
  };

  for (let index = 0; index < lines.length; index++) {
    const line = lines[index];
    let position = 0;
    while (position < line.length) {
      const character = line[position];
      const top = stack[stack.length - 1];
      if (character === '"') {
        let cursor = position + 1;
        while (cursor < line.length && line[cursor] !== '"') {
          cursor += line[cursor] === "\\" ? 2 : 1;
        }
        // JSON strings never span lines: an unterminated one ends the read.
        if (cursor >= line.length) return drafts;
        const text = decodeJsonString(line.slice(position + 1, cursor));
        position = cursor + 1;
        if (!top) continue;
        if (top.kind === "object" && top.key === null) {
          top.key = text;
          top.keyIndex = index;
          top.awaitingColon = true;
          memberKey(top, text, index);
        } else if (top.kind === "object" && !top.awaitingColon) {
          valueString(top, text, index);
          top.key = null;
        }
        continue;
      }
      if (character === ":") {
        if (top && top.kind === "object") top.awaitingColon = false;
        position++;
        continue;
      }
      if (character === "{" || character === "[") {
        if (stack.length === 0 && started) return drafts;
        started = true;
        const opensMember =
          character === "{" &&
          stack.length === 1 &&
          top !== undefined &&
          top.kind === "object" &&
          top.key !== null &&
          PACKAGE_JSON_MEMBER_OBJECTS.has(top.key) &&
          !top.awaitingColon;
        stack.push({
          kind: character === "{" ? "object" : "array",
          member: opensMember && top.key !== null ? top.key : null,
          key: null,
          keyIndex: -1,
          awaitingColon: false,
        });
        position++;
        continue;
      }
      if (character === "}" || character === "]") {
        const closing = stack.pop();
        if (!closing || closing.kind !== (character === "}" ? "object" : "array")) return drafts;
        const parent = stack[stack.length - 1];
        if (parent && parent.kind === "object") parent.key = null;
        position++;
        continue;
      }
      if (character === ",") {
        if (top && top.kind === "object") top.key = null;
        position++;
        continue;
      }
      // Whitespace and scalar literals (numbers, true/false/null): a scalar
      // value ends its key's pair at the next `,` or closer.
      position++;
    }
  }
  // A string `bin` installs one command named after the package, scope
  // stripped (`@acme/tool` installs `tool`). Without a declared name the
  // command is not stated, so nothing is claimed.
  const bin = binString as { target: string; index: number } | null;
  const command = packageName === null ? null : installedBinName(packageName);
  if (bin !== null && command !== null) {
    drafts.push(
      declared("package.executable", `${command}=${bin.target}`, bin.index, lines[bin.index]),
    );
  }
  return drafts;
}

function cargoAssertions(lines: string[]): AssertionDraft[] {
  const drafts: AssertionDraft[] = [];
  let section = "";
  let arraySection = false;
  lines.forEach((line, index) => {
    const bare = stripComment(line).trim();
    const header = tomlHeader(bare);
    if (header) {
      section = header.name;
      arraySection = header.array;
      return;
    }
    // `[[bin]]`, `[[example]]`, ... describe targets, not the package.
    if (arraySection) return;
    const pair = tomlPair(bare);
    if (!pair) return;
    const value = unquote(pair.rawValue);
    if (section === "package" && pair.key === "name") {
      drafts.push(
        declared("package.name", value, index, line),
        declared("package.packaging_system", "cargo", index, line),
      );
    }
    // S07 (ADR-102): the root package version, when it is a literal string.
    // `version.workspace = true` inherits a version and declares none here.
    if (section === "package" && pair.key === "version" && isTomlString(pair.rawValue)) {
      drafts.push(declared("package.version", value, index, line));
    }
    if (section === "dependencies") {
      drafts.push(...dependencyDrafts(pair.key.toLowerCase(), index, line, false));
    }
  });
  return drafts;
}

/** `requirements.txt`, `requirements-dev.txt`, `requirements_test.txt`, `requirements.in.txt`. */
const REQUIREMENTS_FILE = /^requirements(?:[-_.][A-Za-z0-9_.-]+)?\.txt$/;

function isRequirementsFile(sourcePath: string): boolean {
  return REQUIREMENTS_FILE.test(sourcePath.split("/").pop() ?? sourcePath);
}

/**
 * One `package.dependency` claim per pip requirement line (ADR-082; admitted by
 * ADR-055). Options (`-r`, `-c`, `-e`, `--index-url`), VCS and URL-only lines name
 * no distribution by themselves, so they are counted and reported, never guessed
 * into a name. A `name @ url` line names its distribution exactly. A path line
 * is a `package.local_path` claim (S03, ADR-097), not a dependency and not a
 * count diagnostic.
 */
function requirementsAssertions(lines: string[], input: ExtractorFileInput): AssertionDraft[] {
  const drafts: AssertionDraft[] = [];
  let skipped = 0;
  for (let index = 0; index < lines.length; index++) {
    const line = lines[index];
    const bare = line.replace(/(^|\s)#.*$/, "").trim();
    if (bare === "") continue;
    if (bare.startsWith(".") || bare.startsWith("/")) {
      drafts.push(declared("package.local_path", bare, index, line));
      continue;
    }
    if (bare.startsWith("-") || /^[a-z][a-z0-9+.-]*:\/\//i.test(bare)) {
      skipped++;
      continue;
    }
    const name = requirementName(bare);
    if (name === null) {
      skipped++;
      continue;
    }
    drafts.push(...dependencyDrafts(name, index, line, true));
    const url = directReference(bare);
    if (url !== null) drafts.push(...sourceDrafts(name, url, false, index, line));
  }
  if (skipped > 0) {
    input.report?.({
      code: "manifest.requirement_lines_not_interpreted",
      severity: "info",
      message: `${skipped} requirement line(s) were options or URLs and name no distribution by themselves`,
    });
  }
  return drafts;
}

export const manifestExtractor: Extractor = {
  id: "manifest/v1",
  // 1.1.0: array-of-tables headers end a section, extras groups are not
  // dependency tables, PEP 621 dependency arrays are read, and package.json is
  // read by depth rather than by line shape (RC-093); BOM and lone-CR aware
  // lines (RC-096).
  // 1.2.0: pip requirements files are read (ADR-082).
  // 1.3.0: local dependency specifiers are package.local_path claims (ADR-097).
  // 1.4.0: declared capability surface (S07, ADR-102): package.json `bin`,
  // `exports`, `scripts` and `engines`; pyproject console scripts,
  // `requires-python` and the root `version`; the Cargo root `version`.
  // 1.5.0: the GitHub repository and ref a git dependency specifier fetches
  // from (package.dependency_repository / package.dependency_ref, ADR-107).
  version: "1.5.0",
  matches(sourcePath) {
    return (
      basenameIs(sourcePath, "pyproject.toml") ||
      basenameIs(sourcePath, "package.json") ||
      basenameIs(sourcePath, "Cargo.toml") ||
      isRequirementsFile(sourcePath)
    );
  },
  extract(input: ExtractorFileInput) {
    const lines = toLines(input.content);
    if (basenameIs(input.sourcePath, "pyproject.toml")) return pyprojectAssertions(lines, input);
    if (basenameIs(input.sourcePath, "package.json")) return packageJsonAssertions(lines);
    if (isRequirementsFile(input.sourcePath)) return requirementsAssertions(lines, input);
    return cargoAssertions(lines);
  },
};

// ─────────────────────── contract-references/v1 ───────────────────────

/** OpenAPI, Swagger and AsyncAPI documents, by their conventional names. */
const API_CONTRACT_FILE =
  /^(?:(?:openapi|swagger|asyncapi)(?:[-_.][A-Za-z0-9_.-]+)?|[A-Za-z0-9_.-]+\.(?:openapi|asyncapi))\.(?:ya?ml|json)$/i;
const REF_LINE = /^\s*(?:-\s+)?(["']?)\$ref\1\s*:\s*(.+)$/;

/**
 * Literal `$ref` targets of a machine-readable API contract (ADR-082).
 *
 * An in-document pointer (`#/components/...`) references nothing outside the
 * file and is not reported. A relative file reference resolves only to an
 * observed path; a URL is reported as written. None of these is a runtime edge:
 * a contract that references a schema file says where its definitions live,
 * not which service calls which.
 */
export const contractReferenceExtractor: Extractor = {
  id: "contract-references/v1",
  version: "1.0.0",
  subjectScope: "artifact",
  matches(sourcePath) {
    return API_CONTRACT_FILE.test(sourcePath.split("/").pop() ?? sourcePath);
  },
  extract(input: ExtractorFileInput) {
    const drafts: AssertionDraft[] = [];
    toLines(input.content).forEach((line, index) => {
      const match = REF_LINE.exec(line);
      if (!match) return;
      let value = stripYamlComment(match[2]).trim().replace(/,$/, "").trim();
      value = unquote(value);
      if (value === "" || value.startsWith("#") || value.includes("{")) return;
      const range = spanRange(index, index);
      const claim = (predicate: string, object: string): AssertionDraft => ({
        predicate,
        object,
        sourceRange: range,
        evidenceExcerpt: line,
        evidenceClass: "declared",
        authority: "source",
        confidence: "high",
      });
      if (/^[a-z][a-z0-9+.-]*:\/\//i.test(value)) {
        drafts.push(claim("contract.reference.remote", value));
        return;
      }
      const file = value.split("#")[0];
      const joined = posix.normalize(posix.join(posix.dirname(input.sourcePath), file));
      const inside =
        file !== "" && !joined.startsWith("../") && joined !== ".." && !joined.startsWith("/");
      drafts.push(
        inside && input.pathExists(joined)
          ? claim("contract.reference.local", joined)
          : claim("contract.reference.unresolved", value),
      );
    });
    return drafts;
  },
};

// ───────────────────────────── service-spec/v1 ─────────────────────────────

export const serviceSpecExtractor: Extractor = {
  id: "service-spec/v1",
  // 1.1.0: BOM and lone-CR aware lines (RC-096); linear key/value reading (RC-094).
  version: "1.1.0",
  matches(sourcePath) {
    return basenameIs(sourcePath, "spec.yaml") || basenameIs(sourcePath, "spec.yml");
  },
  extract(input: ExtractorFileInput) {
    const drafts: AssertionDraft[] = [];
    const lines = toLines(input.content);
    let block: "service" | "actions" | null = null;

    lines.forEach((line, index) => {
      const pair = keyValue(line);
      if (!pair) return;
      if (pair.indent === 0) {
        if (pair.key === "service") block = "service";
        else if (pair.key === "actions") block = "actions";
        else block = null;
        return;
      }
      if (block === "service") {
        if (pair.key === "name" && pair.value) {
          drafts.push(declared("service.name", pair.value, index, line));
        }
        if (pair.key === "version" && pair.value) {
          drafts.push(declared("service.version", pair.value, index, line));
        }
        return;
      }
      if (block === "actions" && pair.key === "name" && pair.value) {
        // A list item under `actions:` names one action the spec declares.
        if (/^\s*-\s+/.test(stripComment(line))) {
          drafts.push(declared("service.action", pair.value, index, line));
        }
      }
    });
    return drafts;
  },
};

// ─────────────────────── contract-invariants/v1 ───────────────────────

/**
 * Invariant vocabulary this profile recognizes.
 *
 * Each entry names a canonical predicate object and the phrases that evidence
 * it. The extractor reports only that the contract file states the invariant —
 * never that the repository upholds it.
 *
 * A phrase is a sequence of terms that must occur in order within one sentence
 * (a stretch of the line without a `.`). This is what the patterns used to say
 * with `X[^.\n]*Y` gaps, but an unanchored gap rescans to the end of the line
 * from every occurrence of `X`, which is quadratic in the number of occurrences.
 * Searching each term from where the previous one ended reads each sentence a
 * bounded number of times; taking the earliest occurrence of every term is
 * enough, because an earlier end never leaves less room for the terms after it.
 */
const INVARIANT_RULES: { object: string; phrases: RegExp[][] }[] = [
  {
    object: "gate-compatible-ingress",
    phrases: [
      [/\bgate[- ]compatible\b/gi],
      [/\bthrough\s+(?:the\s+)?gate\b/gi],
      [/\bgate\s+ingress\b/gi],
      [/\benters?\s+through\s+gate\b/gi],
    ],
  },
  {
    object: "tenant-context-immutable",
    phrases: [
      [/\btenant[_ ]context\b/gi, /\bimmutable\b/gi],
      [/\bimmutable\b/gi, /\btenant\b/gi],
    ],
  },
  {
    object: "packets-derived-not-mutated",
    phrases: [
      [/\bderivation\b/gi, /\b(?:not|never)\b/gi, /\bmutat/gi],
      [/\bderived?\b/gi, /\brather\s+than\b/gi, /\bmutat/gi],
      [/\bderived?,?\s+(?:not|never)\s+mutat/gi],
      [/\bnever\s+mutat/gi],
    ],
  },
  {
    object: "replay-is-explicit",
    phrases: [
      [/\breplay\b/gi, /\bexplicit\b/gi],
      [/\bexplicit\b/gi, /\breplay\b/gi],
    ],
  },
  {
    object: "lineage-is-reconstructable",
    phrases: [
      [/\blineage\b/gi, /\breconstruct/gi],
      [/\breconstruct\w*\b/gi, /\blineage\b/gi],
      [/\blineage\b/gi, /\btraceable\b/gi],
    ],
  },
];

/** True when `terms` occur in order in `sentence`, each after the previous one ended. */
function phraseOccurs(sentence: string, terms: RegExp[]): boolean {
  let from = 0;
  for (const term of terms) {
    term.lastIndex = from;
    const match = term.exec(sentence);
    if (!match) return false;
    from = match.index + match[0].length;
  }
  return true;
}

/** True when any phrase of the rule occurs within one sentence of the line. */
function statesInvariant(sentences: string[], phrases: RegExp[][]): boolean {
  return phrases.some((terms) => sentences.some((sentence) => phraseOccurs(sentence, terms)));
}

export const contractInvariantsExtractor: Extractor = {
  id: "contract-invariants/v1",
  // 1.1.0: BOM and lone-CR aware lines (RC-096); linear phrase evaluation (RC-094).
  version: "1.1.0",
  matches(sourcePath) {
    return /^contracts\/.+\.(ya?ml|md)$/.test(sourcePath);
  },
  extract(input: ExtractorFileInput) {
    const drafts: AssertionDraft[] = [];
    const lines = toLines(input.content);
    // One assertion per invariant per file: the first line that evidences it.
    const claimed = new Set<string>();
    lines.forEach((line, index) => {
      // `[^.\n]` bounded every gap: no phrase spans a `.`.
      const sentences = line.split(".");
      for (const rule of INVARIANT_RULES) {
        if (claimed.has(rule.object)) continue;
        if (statesInvariant(sentences, rule.phrases)) {
          claimed.add(rule.object);
          drafts.push(declared("contract.invariant", rule.object, index, line));
        }
      }
    });
    if (drafts.length > 0) {
      drafts.push({
        predicate: "contract.declares_invariants",
        object: input.sourcePath,
        sourceRange: spanRange(0, Math.max(0, lines.length - 1)),
        evidenceExcerpt: `contract file stating ${drafts.length} recognized invariant(s)`,
        evidenceClass: "declared",
        authority: "source",
        confidence: "high",
      });
    }
    return drafts;
  },
};
