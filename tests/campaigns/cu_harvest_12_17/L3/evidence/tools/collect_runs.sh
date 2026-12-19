#!/usr/bin/env bash
# CU-HARVEST-12-17 L3: collect Actions run evidence (REST GET only) for one consumer.
# For every active workflow, the latest run on the default branch created in the
# window, plus its jobs (wall-clock started_at/completed_at, conclusion) and each
# job's steps (name, number, conclusion), which the CLI join needs (CU-R8).
#   collect_runs.sh <owner/repo> <branch> <window "YYYY-MM-DD..YYYY-MM-DDTHH:MM:SSZ"> <out.json> [<pinned.json>]
# With <pinned.json> (an earlier output), the run selection is read from it and only the
# jobs of those exact run ids are re-read, so the sample stays pinned at its T0 selection.
# At most one REST call per second (CTO DIRECTIVE CU-D4).
set -euo pipefail
repo="$1"; branch="$2"; window="$3"; out="$4"; pinned="${5:-}"
tmp="$(mktemp -d)"
trap 'rm -rf -- "${tmp:?}"' EXIT
JOBS_JQ='[.jobs[]|{job_id: (.id|tostring), name, status, conclusion, started_at, completed_at,
  steps_ran: ([.steps[]?|select(.conclusion=="success" or .conclusion=="failure")]|length),
  steps: [.steps[]?|{number, name, conclusion, completed_at}]}]'
fetch_jobs() {
  sleep 1
  gh api --method GET "repos/$repo/actions/runs/$1/jobs?filter=latest&per_page=100&page=1" \
    --jq "$JOBS_JQ" >"$tmp/j.json" || echo 'null' >"$tmp/j.json"
}
if [ -n "$pinned" ]; then
  echo '[]' >"$tmp/runs.json"
  n="$(jq '.workflows|length' "$pinned")"
  for ((i = 0; i < n; i++)); do
    jq ".workflows[$i]" "$pinned" >"$tmp/w.json"
    latest="$(jq -r '.latest.run_id // empty' "$tmp/w.json")"
    if [ -n "$latest" ]; then fetch_jobs "$latest"; else echo '[]' >"$tmp/j.json"; fi
    # Keep every pinned job exactly as recorded (no job that appeared later is added) and
    # attach its steps; a step outcome completed after T0 (the window end) is UNKNOWN (null).
    jq --slurpfile j "$tmp/j.json" --arg t0 "${window#*..}" '
      .jobs = [(.jobs // [])[] as $p
        | ([($j[0] // [])[] | select(.job_id == $p.job_id)][0].steps // null) as $s
        | $p + {steps: (if $s == null then null else [$s[] | if (.completed_at // "9") > $t0
            then .conclusion = null else . end] end)}]' "$tmp/w.json" >"$tmp/w2.json"
    jq --slurpfile w "$tmp/w2.json" '. + $w' "$tmp/runs.json" >"$tmp/n.json"
    mv "$tmp/n.json" "$tmp/runs.json"
  done
  jq --slurpfile w "$tmp/runs.json" \
    '.workflows = $w[0] | .source = (.source + "; jobs and steps re-read for the pinned run ids")' \
    "$pinned" >"$out.tmp"
  mv "$out.tmp" "$out"
  exit 0
fi
gh api --method GET "repos/$repo/actions/workflows?per_page=100&page=1" \
  --jq '[.workflows[]|select(.state=="active")|{id,path,name}]' >"$tmp/wf.json"
echo '[]' >"$tmp/runs.json"
for id in $(jq -r '.[].id' "$tmp/wf.json"); do
  sleep 1
  gh api --method GET "repos/$repo/actions/workflows/$id/runs?branch=$branch&created=$window&per_page=100&page=1" \
    --jq '{total: .total_count, latest: (.workflow_runs[0] // null | if . then {run_id: (.id|tostring), head_sha, event, status, conclusion, created_at, path} else null end), window_runs: [.workflow_runs[]|{id, run_started_at, updated_at, conclusion}]}' \
    >"$tmp/r.json" || { jq -n '{total:null,latest:null,error:"runs GET refused"}' >"$tmp/r.json"; }
  latest="$(jq -r '.latest.run_id // empty' "$tmp/r.json")"
  if [ -n "$latest" ]; then fetch_jobs "$latest"; else echo '[]' >"$tmp/j.json"; fi
  jq --argjson id "$id" --slurpfile r "$tmp/r.json" --slurpfile j "$tmp/j.json" --slurpfile wf "$tmp/wf.json" \
    '. + [{workflow_id: $id, path: ($wf[0][]|select(.id==$id)|.path), runs_in_window: $r[0].total,
           latest: $r[0].latest, jobs: $j[0]}]' \
    "$tmp/runs.json" >"$tmp/n.json"
  mv "$tmp/n.json" "$tmp/runs.json"
done
jq -n --arg repo "$repo" --arg branch "$branch" --arg window "$window" --slurpfile w "$tmp/runs.json" \
  '{schema: "cu-harvest-12-17/L3-run-collection/v1", repository: $repo, branch: $branch, window: $window,
    source: "GitHub REST GET actions/workflows, workflows/{id}/runs, runs/{id}/jobs", workflows: $w[0]}' >"$out"
