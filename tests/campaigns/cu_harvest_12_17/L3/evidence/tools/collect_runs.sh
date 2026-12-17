#!/usr/bin/env bash
# CU-HARVEST-12-17 L3: collect Actions run evidence (REST GET only) for one consumer.
# For every active workflow, the latest run on the default branch created in the
# window, plus its jobs (wall-clock started_at/completed_at, conclusion, steps ran).
#   collect_runs.sh <owner/repo> <branch> <window "YYYY-MM-DD..YYYY-MM-DDTHH:MM:SSZ"> <out.json>
set -euo pipefail
repo="$1"; branch="$2"; window="$3"; out="$4"
tmp="$(mktemp -d)"
trap 'rm -rf -- "${tmp:?}"' EXIT
gh api --method GET "repos/$repo/actions/workflows?per_page=100&page=1" \
  --jq '[.workflows[]|select(.state=="active")|{id,path,name}]' >"$tmp/wf.json"
echo '[]' >"$tmp/runs.json"
for id in $(jq -r '.[].id' "$tmp/wf.json"); do
  gh api --method GET "repos/$repo/actions/workflows/$id/runs?branch=$branch&created=$window&per_page=100&page=1" \
    --jq '{total: .total_count, latest: (.workflow_runs[0] // null | if . then {run_id: (.id|tostring), head_sha, event, status, conclusion, created_at, path} else null end), window_runs: [.workflow_runs[]|{id, run_started_at, updated_at, conclusion}]}' \
    >"$tmp/r.json" || { jq -n '{total:null,latest:null,error:"runs GET refused"}' >"$tmp/r.json"; }
  latest="$(jq -r '.latest.run_id // empty' "$tmp/r.json")"
  if [ -n "$latest" ]; then
    gh api --method GET "repos/$repo/actions/runs/$latest/jobs?filter=latest&per_page=100&page=1" \
      --jq '[.jobs[]|{job_id: (.id|tostring), name, status, conclusion, started_at, completed_at, steps_ran: ([.steps[]?|select(.conclusion=="success" or .conclusion=="failure")]|length)}]' \
      >"$tmp/j.json" || echo 'null' >"$tmp/j.json"
  else
    echo '[]' >"$tmp/j.json"
  fi
  jq --argjson id "$id" --slurpfile r "$tmp/r.json" --slurpfile j "$tmp/j.json" --slurpfile wf "$tmp/wf.json" \
    '. + [{workflow_id: $id, path: ($wf[0][]|select(.id==$id)|.path), runs_in_window: $r[0].total,
           latest: $r[0].latest, jobs: $j[0]}]' \
    "$tmp/runs.json" >"$tmp/n.json"
  mv "$tmp/n.json" "$tmp/runs.json"
done
jq -n --arg repo "$repo" --arg branch "$branch" --arg window "$window" --slurpfile w "$tmp/runs.json" \
  '{schema: "cu-harvest-12-17/L3-run-collection/v1", repository: $repo, branch: $branch, window: $window,
    source: "GitHub REST GET actions/workflows, workflows/{id}/runs, runs/{id}/jobs", workflows: $w[0]}' >"$out"
