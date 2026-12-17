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
//   l3-cli-join      a released CLI (inventory.json, env L3_INVENTORY) named as a command word in a
//                    job's line range: the job ran -> EXECUTED, did not run / no run -> DECLARED_ONLY,
//                    no run evidence -> UNKNOWN. A text scan of the job body, so a heuristic: it can
//                    over-count a CLI named in a comment or an echo.
// No run evidence (REST refused) leaves every record UNKNOWN; it is never guessed.
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");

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
const cliPattern = (cli) =>
  new RegExp(`(^|[\\s/;&|("'\`])${cli.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?=\\s|$|["'\`;)])`);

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
    if (latest) {
      const jobs = Object.entries(names).map(([id, n]) => {
        const matched = apiJobsFor(n.display, wf.jobs);
        const states = matched.map(ranOf);
        const ran = states.includes(true)
          ? true
          : states.length > 0 && states.every((s) => s === false)
            ? false
            : null;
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
    // l3-cli-join
    const textLines = src.text.split("\n");
    for (const [jobId, n] of Object.entries(names)) {
      const body = textLines.slice(n.start - 1, n.end).filter((l) => !/^\s*#/.test(l));
      for (const { cli, producer } of clis) {
        const re = cliPattern(cli);
        const at = body.findIndex((l) => re.test(l));
        if (at < 0) continue;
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
          method: "l3-cli-join",
          consumer: { repository: consumer, revision: src.revision, workflow: rel, scope: jobId },
          consumed: { repository: producer, path: `cli:${cli}`, ref: null },
          class: cls,
          self: producer.toLowerCase() === consumer.toLowerCase(),
          basis: [`${cli} named at ${rel}:${n.start + at}`, basis],
          run,
        });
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
