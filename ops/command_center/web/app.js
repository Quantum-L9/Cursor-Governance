// L9 Command Center — read-only renderer (ADR-0062).
// Every value comes from the served snapshot. Nothing is inferred, defaulted or
// colored green here: the state badge is the observation's own state, and text
// is written with textContent only (no HTML from data).

const VIEWS = ["executive", "ci", "agents", "strategy", "infrastructure", "semantics"];
const STATE_LABEL = {
  available: "available",
  partial: "PARTIAL",
  stale: "STALE",
  unavailable: "UNKNOWN",
  conflicting: "CONFLICT",
  not_applicable: "n/a",
};

const current = { view: "executive", window: "today", payload: null };

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function safeLink(url, label) {
  if (typeof url !== "string" || !/^https:\/\/github\.com\//.test(url)) {
    return el("span", "link-text", label);
  }
  const anchor = el("a", "evidence-link", label);
  anchor.href = url;
  anchor.rel = "noopener noreferrer";
  anchor.target = "_blank";
  return anchor;
}

function formatValue(obs) {
  if (obs.state === "unavailable") return "Unknown";
  if (obs.state === "not_applicable") return "n/a";
  if (obs.value === null || obs.value === undefined) return "Unknown";
  return obs.unit ? `${obs.value} ${obs.unit}` : String(obs.value);
}

function barChart(counts) {
  const entries = Object.entries(counts || {}).filter(([, v]) => typeof v === "number");
  if (!entries.length) return null;
  const max = Math.max(...entries.map(([, v]) => v), 1);
  const ns = "http://www.w3.org/2000/svg";
  const rowHeight = 18;
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 320 ${entries.length * rowHeight + 4}`);
  svg.setAttribute("class", "bars");
  svg.setAttribute("role", "img");
  entries.forEach(([key, value], index) => {
    const y = index * rowHeight + 2;
    const label = document.createElementNS(ns, "text");
    label.setAttribute("x", "0");
    label.setAttribute("y", String(y + 12));
    label.textContent = key;
    const bar = document.createElementNS(ns, "rect");
    bar.setAttribute("x", "150");
    bar.setAttribute("y", String(y + 2));
    bar.setAttribute("height", "12");
    bar.setAttribute("width", String(Math.max(1, (value / max) * 130)));
    bar.setAttribute("class", `bar bar-${key.replace(/[^a-z_]/gi, "")}`);
    const count = document.createElementNS(ns, "text");
    count.setAttribute("x", "316");
    count.setAttribute("y", String(y + 12));
    count.setAttribute("text-anchor", "end");
    count.textContent = String(value);
    svg.append(label, bar, count);
  });
  return svg;
}

// What changed since an earlier snapshot, only where the snapshot itself says the
// pair is comparable. A non-comparable pair states why; no change is implied.
function comparisonLines(obs) {
  const lines = [];
  const comparison = current.payload?.snapshot?.comparison || {};
  for (const [label, pair] of Object.entries(comparison)) {
    const name = label.replace(/_/g, " ");
    if (pair?.state !== "available") continue;
    const metric = pair.metrics?.[obs.metric_id];
    if (!metric) continue;
    if (!metric.comparable) {
      lines.push(
        el("p", "comparison", `Since ${name}: not comparable (${metric.reasons.join("; ")})`),
      );
      continue;
    }
    const before = metric.earlier.value;
    const delta = typeof obs.value === "number" ? obs.value - before : null;
    const sign = delta > 0 ? "+" : "";
    const change = delta === null ? "" : ` (${sign}${Number(delta.toFixed(2))})`;
    lines.push(el("p", "comparison", `Since ${name}: ${before} → ${formatValue(obs)}${change}`));
  }
  return lines;
}

function tile(obs) {
  const card = el("article", `tile state-${obs.state}`);
  const head = el("div", "tile-head");
  head.append(el("h3", "tile-label", obs.label));
  head.append(el("span", `badge badge-${obs.state}`, STATE_LABEL[obs.state] || obs.state));
  card.append(head);
  card.append(el("div", "tile-value", formatValue(obs)));
  const meta = el("div", "tile-meta");
  meta.append(el("span", "kind", obs.measure_kind === "interval" ? "interval" : "point in time"));
  if (obs.coverage) {
    meta.append(
      el(
        "span",
        "coverage",
        `coverage ${obs.coverage.scope_observed}/${obs.coverage.scope_declared}`,
      ),
    );
  }
  card.append(meta);
  for (const line of comparisonLines(obs)) card.append(line);
  if (obs.reason) card.append(el("p", "reason", obs.reason));
  if (obs.next_proof) card.append(el("p", "next-proof", `Next proof: ${obs.next_proof}`));
  for (const limitation of obs.limitations || []) card.append(el("p", "limitation", limitation));
  const detail = obs.detail || {};
  const chart = barChart(detail.by_outcome || detail.by_verdict || detail.by_lifecycle);
  if (chart) card.append(chart);
  if ((obs.links || []).length) {
    const list = el("ul", "links");
    for (const link of obs.links.slice(0, 8)) {
      const item = el("li");
      item.append(safeLink(link.url, link.label));
      list.append(item);
    }
    card.append(list);
  }
  const more = el("details", "detail");
  more.append(el("summary", null, "Evidence detail"));
  more.append(el("p", "source", `Source: ${obs.source_locator}`));
  more.append(el("p", "observed", `Observed: ${obs.observed_at}`));
  if (obs.coverage) more.append(el("pre", "json", JSON.stringify(obs.coverage, null, 2)));
  if (obs.detail !== undefined) more.append(el("pre", "json", JSON.stringify(obs.detail, null, 2)));
  if (obs.conflicts) more.append(el("pre", "json", JSON.stringify(obs.conflicts, null, 2)));
  card.append(more);
  return card;
}

function renderProvenance(payload) {
  const box = document.getElementById("provenance");
  box.replaceChildren();
  if (!payload?.snapshot) {
    box.className = "provenance state-unavailable";
    box.append(el("strong", null, "No valid snapshot for this window. "));
    box.append(el("span", null, payload?.reason || "Snapshot unavailable."));
    if (payload?.next_proof) box.append(el("span", null, ` Next: ${payload.next_proof}`));
    return;
  }
  const snap = payload.snapshot;
  const fresh = payload.freshness || {};
  box.className = `provenance ${fresh.stale ? "state-stale" : "state-current"}`;
  const scope = snap.fleet || {};
  const repos = (snap.views.executive || []).find((o) => o.metric_id === "exec.repositories");
  const cov = repos?.coverage;
  const eastern = new Date(snap.generated_at).toLocaleString("en-US", {
    timeZone: "America/New_York",
    dateStyle: "medium",
    timeStyle: "short",
  });
  const parts = [
    ["Digest", snap.digest.slice(0, 19)],
    ["Generated", `${eastern} ET`, snap.generated_at],
    ["Age", fresh.age_hours === undefined ? "unknown" : `${fresh.age_hours} h`],
    ["Coverage", cov ? `${cov.scope_observed}/${cov.scope_declared} repos` : "unknown"],
    ["Window", `${snap.window.start_utc} → ${snap.window.end_utc}`],
    ["Scope", `${scope.state} · ${(scope.in_scope || []).length} repos · ${scope.kind}`],
  ];
  for (const [key, value, hover] of parts) {
    const item = el("span", "prov-item");
    if (hover) item.title = hover;
    item.append(el("b", null, `${key}: `), el("span", null, value));
    box.append(item);
  }
  const freshness = el("span", `badge ${fresh.stale ? "badge-stale" : "badge-current"}`);
  freshness.textContent = fresh.stale ? `STALE — ${(fresh.reasons || []).join("; ")}` : "current";
  box.append(freshness);
}

function renderView() {
  const main = document.getElementById("view");
  main.replaceChildren();
  const payload = current.payload;
  if (!payload?.snapshot) {
    main.append(el("p", "empty", "Nothing to show: no valid snapshot. Unknown is not zero."));
    return;
  }
  const observations = payload.snapshot.views[current.view] || [];
  for (const obs of observations) main.append(tile(obs));
}

// Each window change supersedes the previous request: the older one is aborted, and
// a response is rendered only if it still belongs to the window selected now, so an
// out-of-order reply can never show one window's data under another's label.
let inflight = null;

async function load() {
  const requested = current.window;
  if (inflight) inflight.abort();
  const controller = new AbortController();
  inflight = controller;
  let payload;
  try {
    const response = await fetch(`/api/snapshot?window=${encodeURIComponent(requested)}`, {
      cache: "no-store",
      signal: controller.signal,
    });
    payload = await response.json();
  } catch (error) {
    if (controller.signal.aborted) return;
    payload = { reason: `dashboard could not reach its local server: ${error}` };
  }
  if (controller !== inflight || requested !== current.window) return;
  const served = payload?.snapshot?.window?.kind;
  if (served && served !== requested) {
    payload = { reason: `server returned window ${served} for request ${requested}; not shown` };
  }
  inflight = null;
  current.payload = payload;
  renderProvenance(current.payload);
  renderView();
}

function selectView(view) {
  if (!VIEWS.includes(view)) return;
  current.view = view;
  for (const button of document.querySelectorAll("[data-view]")) {
    button.setAttribute("aria-selected", String(button.dataset.view === view));
  }
  renderView();
}

for (const button of document.querySelectorAll("[data-view]")) {
  button.addEventListener("click", () => selectView(button.dataset.view));
}
document.getElementById("window").addEventListener("change", (event) => {
  current.window = event.target.value;
  load();
});
load();
// Re-read the served snapshot periodically. This never triggers collection: the
// server only reads what the collector already published.
const RELOAD_MS = 60_000;
setInterval(() => {
  if (document.visibilityState === "visible") load();
}, RELOAD_MS);
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") load();
});
