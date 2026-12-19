#!/usr/bin/env node
// CU-HARVEST-12-17 L3: executed-consumption census, source_bound on l9-meta-injector main.
//
//   node consumption.js <meta-dist-dir> <out.json> <owner/repo>=<clone>[=<runs.json>] ...
//
// Uses ONLY the shipped Meta functions workflowStructureExtractor and
// classifyExecutedConsumption (the same join META-EXEC cd1.js runs), over
// l9.workflow-run-evidence/v1 built from collect_runs.sh output. Two L3 rules
// are added and labelled `method` on every record:
//   meta-classifier  checkout-based records, exactly as classifyExecutedConsumption emits them
//   l3-uses-join     `uses:` of a Quantum-L9 reusable workflow or action: the job ran -> EXECUTED,
//                    no run in the window -> DECLARED_ONLY, no run evidence at all -> UNKNOWN.
//                    (A `uses:` is executed by the runner; it is not a checkout.)
//   l3-cli-join      a released CLI (inventory.json, env L3_INVENTORY) that is the COMMAND WORD of a
//                    shell command in a `run:` step (CTO REMEDIATE CU-R8). Execution needs that
//                    step's own run outcome: step success/failure -> EXECUTED, step skipped or job not
//                    run -> DECLARED_ONLY, step not matched in the run's API steps -> UNKNOWN, no run
//                    in the window -> DECLARED_ONLY, no run evidence -> UNKNOWN. A CLI named as an
//                    argument (`uv sync --no-install-package l9-ci`), in a comment or in an echo is
//                    not an invocation and yields no record. Line numbers are raw source lines.
// No run evidence (REST refused) leaves every record UNKNOWN; it is never guessed.
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");

// ---- pure helpers (exported for tests/campaigns/cu_harvest_12_17/L3/test_l3_regressions.py) ----

const indentOf = (line) => /^(\s*)/.exec(line)[1].length;
const blank = (line) => /^\s*(#.*)?$/.test(line);

function unquote(value) {
  const v = value.replace(/\s+#.*$/, "").trim();
  const quoted = /^(["'])(.*)\1$/.exec(v);
  return quoted ? quoted[2] : v;
}

/** Steps of one job, from 1-based raw lines [start, end] of `lines` (the whole file). */
function parseSteps(lines, start, end) {
  const steps = [];
  let i = start - 1;
  const last = Math.min(end, lines.length) - 1;
  let stepsIndent = null;
  for (; i <= last; i += 1) {
    const m = /^(\s*)steps:\s*$/.exec(lines[i]);
    if (m) {
      stepsIndent = m[1].length;
      i += 1;
      break;
    }
  }
  if (stepsIndent === null) return steps;
  let itemIndent = null;
  let current = null;
  for (; i <= last; i += 1) {
    const line = lines[i];
    if (blank(line)) continue;
    const ind = indentOf(line);
    if (ind <= stepsIndent) break;
    const item = /^(\s*)-\s+(.*)$/.exec(line);
    if (item && (itemIndent === null || item[1].length === itemIndent)) {
      itemIndent = item[1].length;
      current = { name: null, run: [], line: i + 1 };
      steps.push(current);
      const rest = item[2];
      const keyIndent = itemIndent + 2;
      parseKey(lines, i, rest, keyIndent, current);
      continue;
    }
    if (current && ind === itemIndent + 2) parseKey(lines, i, line.trim(), itemIndent + 2, current);
  }
  return steps;
}

function parseKey(lines, i, text, keyIndent, step) {
  const kv = /^([A-Za-z_-]+):\s*(.*)$/.exec(text);
  if (!kv) return;
  if (kv[1] === "name") step.name = unquote(kv[2]);
  if (kv[1] !== "run") return;
  const value = kv[2].replace(/\s+#.*$/, "");
  if (/^[|>][-+0-9]*\s*$/.test(value)) {
    for (let j = i + 1; j < lines.length; j += 1) {
      if (lines[j].trim() === "") continue;
      if (indentOf(lines[j]) <= keyIndent) break;
      step.run.push({ line: j + 1, text: lines[j].trim() });
    }
  } else if (value.trim()) {
    step.run.push({ line: i + 1, text: unquote(value) });
  }
}

const WRAPPERS_RUN = new Set(["uv", "poetry", "pdm", "pipx", "hatch", "rye"]);
const WRAPPERS_ONE = new Set(["exec", "time", "env", "sudo", "command", "nohup", "uvx", "npx"]);

/** Command words of one logical shell line: the program each command segment runs. */
function commandWords(text) {
  const words = [];
  for (const segment of text.split(/&&|\|\||[;|`]|\$\(/)) {
    const tokens = segment.trim().split(/\s+/).filter(Boolean);
    let k = 0;
    const skipFlagsAndAssignments = () => {
      while (
        k < tokens.length &&
        (/^[A-Za-z_][A-Za-z0-9_]*=/.test(tokens[k]) ||
          tokens[k].startsWith("-") ||
          tokens[k] === "!")
      )
        k += 1;
    };
    skipFlagsAndAssignments();
    for (let guard = 0; guard < 4 && k < tokens.length; guard += 1) {
      if (WRAPPERS_RUN.has(tokens[k]) && tokens[k + 1] === "run") k += 2;
      else if (WRAPPERS_ONE.has(tokens[k])) k += 1;
      else break;
      skipFlagsAndAssignments();
    }
    if (k < tokens.length) {
      const word = tokens[k].replace(/^["']|["']$/g, "");
      words.push(word.split("/").pop());
    }
  }
  return words;
}

/** Steps of a job that invoke `cli` as a command word; raw 1-based source line per step. */
function cliInvocations(lines, start, end, cli) {
  const out = [];
  for (const step of parseSteps(lines, start, end)) {
    if (!step.run.length) continue;
    // Join backslash continuations into logical lines, attributed to their first raw line.
    const logical = [];
    for (const r of step.run) {
      const prev = logical.at(-1);
      if (prev?.continued) {
        prev.text += ` ${r.text.replace(/\\$/, "")}`;
        prev.continued = r.text.endsWith("\\");
      } else {
        logical.push({
          line: r.line,
          text: r.text.replace(/\\$/, ""),
          continued: r.text.endsWith("\\"),
        });
      }
    }
    // A `--help` / `--version` probe runs the binary but uses none of the capability
    // (Meta's extractor separates it as workflow.run_help_probe): not an invocation.
    const probe = (text) =>
      new RegExp(
        `(^|[\\s/"'])${cli.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}["']?\\s+(--help|-h|--version|-V)\\b`,
      ).test(text);
    const live = logical.filter((l) => !l.text.startsWith("#"));
    const hit = live.find((l) => commandWords(l.text).includes(cli) && !probe(l.text));
    // An executable PATH to the CLI given as an argument (`--assurance "${BIN}/l9-assurance"`
    // to a wrapper, `test -x .../bin/l9-memory`) may or may not run it: recorded as an
    // indirect reference, whose class is UNKNOWN. A bare-word argument such as
    // `--no-install-package l9-ci` names a package, not an executable: no record.
    const escaped = cli.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const pathRef = new RegExp(`\\/${escaped}["']?(?=\\s|$|[;)|&])`);
    const indirect = hit ? null : live.find((l) => pathRef.test(l.text) && !probe(l.text));
    const found = hit ?? indirect;
    if (!found) continue;
    const first = step.run[0].text;
    out.push({
      step_name: step.name ?? `Run ${first}`,
      named: step.name !== null,
      run_first_line: first,
      line: found.line,
      indirect: !hit,
    });
  }
  return out;
}

/** The API step (name, conclusion) of a run that is this invocation's step, or null. */
function apiStepFor(inv, apiSteps) {
  const steps = apiSteps ?? [];
  return (
    steps.find((s) => s.name === inv.step_name) ??
    (inv.named
      ? null
      : (steps.find((s) => s.name.startsWith(`Run ${inv.run_first_line}`.slice(0, 60))) ?? null))
  );
}

/** Class of a CLI invocation from its job's ran state and its API step. */
function cliStepClass(jobRan, apiStep) {
  if (jobRan === false) return "DECLARED_ONLY";
  if (!apiStep) return "UNKNOWN";
  if (apiStep.conclusion === "success" || apiStep.conclusion === "failure") return "EXECUTED";
  if (apiStep.conclusion === "skipped" || apiStep.conclusion === "cancelled")
    return "DECLARED_ONLY";
  return "UNKNOWN";
}

module.exports = { parseSteps, commandWords, cliInvocations, apiStepFor, cliStepClass };

if (require.main === module) main();

function main() {
  const [distDir, outPath, ...specs] = process.argv.slice(2);
  const { workflowStructureExtractor } = require(path.resolve(distDir, "extractors"));
  const { classifyExecutedConsumption } = require(path.resolve(distDir, "executed_consumption"));
  const metaHead = execFileSync("git", ["-C", path.resolve(distDir, ".."), "rev-parse", "HEAD"])
    .toString()
    .trim();

  function git(clone, args) {
    return execFileSync("git", ["-C", clone, ...args], {
      stdio: ["ignore", "pipe", "ignore"],
    }).toString();
  }

  function contentAt(clone, sha, file) {
    try {
      return { text: git(clone, ["show", `${sha}:${file}`]), revision: sha };
    } catch {
      try {
        git(clone, ["fetch", "-q", "--depth=1", "origin", sha]);
        return { text: git(clone, ["show", `${sha}:${file}`]), revision: sha };
      } catch {
        return null;
      }
    }
  }

  function extract(sourcePath, content) {
    return workflowStructureExtractor
      .extract({
        subjectId: "repo:x",
        sourcePath,
        content,
        contentHash: "sha256:0",
        pathExists: () => false,
      })
      .map((d) => ({
        predicate: d.predicate,
        object: d.object,
        source_path: sourcePath,
        source_range: { start_line: d.sourceRange.start_line, end_line: d.sourceRange.end_line },
      }));
  }

  // job id -> display-name prefix, read from `name:` inside the job's line range (heuristic).
  function jobNames(assertions, text) {
    const lines = text.split("\n");
    const jobs = assertions
      .filter((a) => a.predicate === "workflow.job")
      .sort((a, b) => a.source_range.start_line - b.source_range.start_line);
    const out = {};
    jobs.forEach((job, i) => {
      const start = job.source_range.start_line;
      const end = i + 1 < jobs.length ? jobs[i + 1].source_range.start_line - 1 : lines.length;
      let display = job.object;
      for (let n = start; n < end; n += 1) {
        // The job's own `name:` value: strip a trailing comment and one pair of
        // matching outer quotes only, so an apostrophe inside the name survives.
        const m = /^ {4}name:\s*(.*?)\s*$/.exec(lines[n] ?? "");
        if (m) {
          let value = m[1].replace(/\s+#.*$/, "");
          const quoted = /^(["'])(.*)\1$/.exec(value);
          if (quoted) value = quoted[2];
          display = value.split("${{")[0].trim() || job.object;
          break;
        }
      }
      out[job.object] = { display, start, end };
    });
    return out;
  }

  function apiJobsFor(display, jobs) {
    return (jobs ?? []).filter(
      (j) =>
        j.name === display ||
        j.name.startsWith(`${display} (`) ||
        j.name.startsWith(`${display} / `) ||
        (display.length > 3 && j.name.startsWith(display)),
    );
  }

  const ranOf = (j) =>
    j.conclusion === "skipped" || j.conclusion === "cancelled"
      ? false
      : j.steps_ran > 0 || j.conclusion === "success" || j.conclusion === "failure"
        ? true
        : null;

  const clis = [];
  if (process.env.L3_INVENTORY) {
    for (const rec of JSON.parse(fs.readFileSync(process.env.L3_INVENTORY, "utf8"))) {
      for (const s of rec.python_scripts)
        if (s.script) clis.push({ cli: s.script, producer: rec.repo });
      for (const n of rec.npm)
        for (const b of Object.keys(n.bin ?? {})) clis.push({ cli: b, producer: rec.repo });
    }
  }

  const all = [];
  const sources = [];
  for (const spec of specs) {
    const [consumer, clone, runsPath] = spec.split("=");
    const head = git(clone, ["rev-parse", "HEAD"]).trim();
    const collection = runsPath ? JSON.parse(fs.readFileSync(runsPath, "utf8")) : null;
    const wfDir = path.join(clone, ".github", "workflows");
    const files = fs.existsSync(wfDir)
      ? fs
          .readdirSync(wfDir)
          .filter((f) => /\.ya?ml$/.test(f))
          .sort()
      : [];
    const byRevision = new Map();
    const evidenceRuns = [];
    for (const f of files) {
      const rel = `.github/workflows/${f}`;
      const wf = collection?.workflows.find((w) => w.path === rel);
      const latest = wf?.latest ?? null;
      let src = { text: fs.readFileSync(path.join(clone, rel), "utf8"), revision: head };
      let revisionNote = "source at clone HEAD";
      if (latest) {
        const at = contentAt(clone, latest.head_sha, rel);
        if (at) {
          src = at;
          revisionNote = "source at the run's head_sha";
        } else revisionNote = "run head_sha unreadable; source at clone HEAD";
      }
      const assertions = extract(rel, src.text);
      const names = jobNames(assertions, src.text);
      const list = byRevision.get(src.revision) ?? [];
      list.push(...assertions);
      byRevision.set(src.revision, list);
      sources.push({
        consumer,
        workflow: rel,
        revision: src.revision,
        note: revisionNote,
        run: latest?.run_id ?? null,
        runs_in_window: wf?.runs_in_window ?? null,
      });
      const apiSteps = {};
      if (latest) {
        const jobs = Object.entries(names).map(([id, n]) => {
          const matched = apiJobsFor(n.display, wf.jobs);
          const states = matched.map(ranOf);
          const ran = states.includes(true)
            ? true
            : states.length > 0 && states.every((s) => s === false)
              ? false
              : null;
          apiSteps[id] = matched.flatMap((j) => j.steps ?? []);
          return {
            job: id,
            job_id: matched[0]?.job_id,
            ran,
            conclusion: matched[0]?.conclusion ?? undefined,
          };
        });
        evidenceRuns.push({
          repository: consumer,
          revision: src.revision,
          workflow: rel,
          run_id: latest.run_id,
          jobs,
        });
      }
      // l3-cli-join: command word in a `run:` step + that step's own outcome (CU-R8).
      const textLines = src.text.split("\n");
      for (const [jobId, n] of Object.entries(names)) {
        for (const { cli, producer } of clis) {
          for (const inv of cliInvocations(textLines, n.start, n.end, cli)) {
            let cls;
            let basis;
            let run = null;
            if (!collection) {
              cls = "UNKNOWN";
              basis =
                "run evidence unavailable for this consumer (REST GET refused for an unattached repository)";
            } else if (!latest) {
              cls = "DECLARED_ONLY";
              basis = `no run of ${rel} on ${collection.branch} in window ${collection.window}`;
            } else {
              const job = evidenceRuns.at(-1).jobs.find((j) => j.job === jobId);
              const step = apiStepFor(inv, apiSteps[jobId]);
              if (job?.ran == null) {
                cls = "UNKNOWN";
                basis = `run ${latest.run_id} job ${jobId}: job-scope join unresolved: no API job of that run matched this job`;
              } else {
                cls = cliStepClass(job.ran, step);
                basis =
                  `run ${latest.run_id} job ${jobId} ran=${job.ran}; step "${inv.step_name}" ` +
                  (step
                    ? `conclusion=${step.conclusion}`
                    : "step-scope join unresolved: no API step of that job matched this step");
              }
              run = { run_id: latest.run_id, job_id: job?.job_id };
            }
            if (inv.indirect && cls === "EXECUTED") {
              // The step ran, but the step only HANDED a path to the CLI to something else.
              cls = "UNKNOWN";
              basis +=
                "; indirect: the CLI path is an argument, so whether it executed is not establishable";
            }
            all.push({
              method: "l3-cli-join",
              consumer: {
                repository: consumer,
                revision: src.revision,
                workflow: rel,
                scope: jobId,
              },
              consumed: { repository: producer, path: `cli:${cli}`, ref: null },
              class: cls,
              self: producer.toLowerCase() === consumer.toLowerCase(),
              basis: [
                inv.indirect
                  ? `indirect: a path to ${cli} is an argument at ${rel}:${inv.line} (step "${inv.step_name}")`
                  : `${cli} is the command word at ${rel}:${inv.line} (step "${inv.step_name}")`,
                basis,
              ],
              run,
            });
          }
        }
      }
      // l3-uses-join
      for (const a of assertions) {
        if (
          a.predicate !== "workflow.uses_reusable_workflow" &&
          a.predicate !== "workflow.uses_action"
        )
          continue;
        const m = /^Quantum-L9\/([^/@]+)(\/[^@]*)?@?(.*)$/i.exec(a.object);
        if (!m) continue;
        const jobId =
          Object.entries(names).find(
            ([, n]) => a.source_range.start_line >= n.start && a.source_range.start_line <= n.end,
          )?.[0] ?? "UNKNOWN";
        let cls;
        let basis;
        let run = null;
        if (!collection) {
          cls = "UNKNOWN";
          basis =
            "run evidence unavailable for this consumer (REST GET refused for an unattached repository)";
        } else if (!latest) {
          cls = "DECLARED_ONLY";
          basis = `no run of ${rel} on ${collection.branch} in window ${collection.window}`;
        } else {
          const job = evidenceRuns.at(-1).jobs.find((j) => j.job === jobId);
          cls = job?.ran === true ? "EXECUTED" : job?.ran === false ? "DECLARED_ONLY" : "UNKNOWN";
          basis = `run ${latest.run_id} job ${jobId} ran=${job?.ran ?? null}${job?.conclusion ? ` (${job.conclusion})` : ""}${job?.ran == null ? "; job-scope join unresolved: no API job of that run matched this job" : ""}`;
          run = { run_id: latest.run_id, job_id: job?.job_id };
        }
        all.push({
          method: "l3-uses-join",
          consumer: { repository: consumer, revision: src.revision, workflow: rel, scope: jobId },
          consumed: { repository: `Quantum-L9/${m[1]}`, path: m[2] ?? "", ref: m[3] || null },
          class: cls,
          self: `quantum-l9/${m[1]}`.toLowerCase() === consumer.toLowerCase(),
          basis: [`${a.predicate} ${a.object} @${rel}:${a.source_range.start_line}`, basis],
          run,
        });
      }
    }
    const evidence = {
      schema: "l9.workflow-run-evidence/v1",
      provenance: collection
        ? `CU-HARVEST-12-17 L3 REST read (${collection.source}), branch ${collection.branch}, window ${collection.window}; latest run per workflow; job ran derived from conclusion and step conclusions; no invoked attestations`
        : "none: REST GET refused for this repository in this session",
      runs: evidenceRuns,
    };
    for (const [revision, assertions] of byRevision) {
      for (const r of classifyExecutedConsumption(consumer, revision, assertions, evidence)) {
        if (!collection && r.class !== "UNKNOWN") {
          r.basis.push(
            "no run evidence: classifier saw no run, so DECLARED_ONLY here means 'not attested', re-labelled UNKNOWN by L3",
          );
          r.class = "UNKNOWN";
        }
        all.push({ method: "meta-classifier", ...r });
      }
    }
  }

  const counts = {};
  for (const r of all) {
    const k = `${r.method}:${r.class}`;
    counts[k] = (counts[k] ?? 0) + 1;
  }
  fs.writeFileSync(
    outPath,
    `${JSON.stringify(
      {
        schema: "cu-harvest-12-17/L3-consumption/v1",
        source_bound: true,
        meta: {
          repository: "Quantum-L9/l9-meta-injector",
          revision: metaHead,
          extractor: `${workflowStructureExtractor.id}@${workflowStructureExtractor.version}`,
          note: "dist built from source at this revision (npm ci && npm run build); not a release",
        },
        meta_pr_233:
          "UNKNOWN: Meta PR #233 is not in local history; its contribution is not represented",
        counts,
        sources,
        records: all,
      },
      null,
      1,
    )}\n`,
  );
  console.log(JSON.stringify(counts));
}
