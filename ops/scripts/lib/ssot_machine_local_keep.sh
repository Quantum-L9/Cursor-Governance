#!/usr/bin/env bash
# Machine-local paths that survive activate_fresh swap and /ff catch-up.
# Same contract as .venv: never delete, never print contents, never use as
# overwrite fodder when origin starts tracking a colliding name.
# shellcheck shell=bash

# Tracked or untracked corpus bytes that /ff must not clobber (like .venv).
ssot_is_ff_corpus_keep() {
  local rel="${1#./}"
  case "$rel" in
    TODO.md|docs/plans/*|reports/repo-index/*|reports/repo-index)
      return 0
      ;;
  esac
  return 1
}

ssot_is_machine_local_keep() {
  local rel="${1#./}"
  case "$rel" in
    .venv|.venv/*|.env.local|env.local|.claude/settings.local.json|.env.*.local)
      return 0
      ;;
  esac
  return 1
}

# Historical chat transcripts, session caches and learning output that main stops
# tracking (CG-HISTORICAL-INTELLIGENCE-RETIREMENT-01). Git deletes a clean
# tracked file from the worktree when the catch-up target no longer tracks it,
# so /ff copies these aside first and writes them back. One path per line.
ssot_untracked_history_paths() {
  cat <<'PATHS'
intelligence/context-memory/sessions/2026-02-10-20.json
intelligence/context-memory/sessions/2026-02-15-15.json
intelligence/context-memory/sessions/2026-02-15-18.json
intelligence/context-memory/sessions/2026-03-01-14.json
intelligence/context-memory/sessions/2026-03-16-14.json
intelligence/context-memory/sessions/2026-03-16-15.json
intelligence/context-memory/sessions/2026-03-26-16.json
intelligence/context-memory/sessions/2026-03-26-19.json
intelligence/context-memory/sessions/2026-03-27-00.json
intelligence/context-memory/sessions/2026-04-07-09.json
intelligence/context-memory/sessions/index.json
intelligence/meta-learning/meta-learning-log.md
learning/failures/formal_lessons_pending.json
learning/failures/lessons_review_log.jsonl
learning/failures/reasoning_insights.md
workflows/Dags-Harvest/DAG-Harvest-1.md
workflows/Dags-Harvest/DAG-Harvest-2.md
workflows/Dags-Harvest/DAG-Harvest-3.md
workflows/Dags-Harvest/DAG-Harvest-4.md
workflows/Dags-Harvest/DAG-Harvest-5.md
workflows/Dags-Harvest/DAG-Harvest-6-MAKE DAGS.md
PATHS
}

# Carry keep-list from a just-moved bak (or any donor) onto dest.
# .venv is moved (do not duplicate). Secret files are copied (bak keeps a copy).
# Dest wins if the path already exists. Never prints file contents.
ssot_carry_machine_local() {
  local src="${1:-}" dest="${2:-}"
  local rel base f dest_dir
  [ -n "$src" ] && [ -d "$src" ] || return 0
  [ -n "$dest" ] && [ -d "$dest" ] || return 0

  if [ -e "$src/.venv" ] && [ ! -e "$dest/.venv" ]; then
    if mv "$src/.venv" "$dest/.venv" 2>/dev/null; then
      echo "OK: carried .venv from bak"
    elif cp -a "$src/.venv" "$dest/.venv" 2>/dev/null; then
      echo "OK: copied .venv from bak"
    else
      echo "WARNING: failed to carry .venv from bak" >&2
    fi
  fi

  for rel in .env.local env.local .claude/settings.local.json; do
    if { [ -e "$src/$rel" ] || [ -L "$src/$rel" ]; } && [ ! -e "$dest/$rel" ]; then
      dest_dir="$(dirname "$dest/$rel")"
      mkdir -p "$dest_dir" 2>/dev/null || true
      if cp -p "$src/$rel" "$dest/$rel" 2>/dev/null; then
        chmod go-rwx "$dest/$rel" 2>/dev/null || true
        echo "OK: carried $rel from bak"
      else
        echo "WARNING: failed to carry $rel from bak" >&2
      fi
    fi
  done

  for f in "$src"/.env.*.local; do
    [ -e "$f" ] || continue
    base="$(basename "$f")"
    if [ ! -e "$dest/$base" ]; then
      if cp -p "$f" "$dest/$base" 2>/dev/null; then
        chmod go-rwx "$dest/$base" 2>/dev/null || true
        echo "OK: carried $base from bak"
      else
        echo "WARNING: failed to carry $base from bak" >&2
      fi
    fi
  done
}
