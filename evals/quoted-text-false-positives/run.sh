#!/usr/bin/env bash
# Runs the task once per condition in fresh workspaces under $OUT.
# Usage: run.sh [with|without ...]   (default: both, in parallel)
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(git -C "$HERE" rev-parse --show-toplevel)"
BASE="$(git -C "$REPO" rev-parse 117cc0e^)"
OUT="${OUT:-/tmp/jw-eval/$(date +%Y%m%d-%H%M%S)}"
MODEL="${MODEL:-claude-opus-5-5}"
EFFORT="${EFFORT:-xhigh}"
MAX_TURNS="${MAX_TURNS:-100}"
TIME_LIMIT="${TIME_LIMIT:-2400}"   # seconds per run
PERM="${PERM:-auto}"
PROMPT="$(cat "$HERE/prompt.md")"

# The workspace holds the base tree without git history, so the fix commit is not reachable.
workspace() {
  local dir="$1" cond="$2"
  local paths=(.)
  # "without" drops the repository's own agent instructions and configuration.
  if [ "$cond" = without ]; then
    paths+=(':(exclude)CLAUDE.md' ':(exclude)AGENTS.md' ':(exclude).claude' ':(exclude).codex')
  fi
  mkdir -p "$dir"
  git -C "$REPO" archive "$BASE" -- "${paths[@]}" | tar -x -C "$dir"
  git -C "$dir" init -q
  git -C "$dir" add -A
  git -C "$dir" -c user.name=eval -c user.email=eval@localhost commit -qm base
}

run_one() {
  local cond="$1" ws="$OUT/$1/repo"
  local extra=()
  # "without": no user settings, plugins, hooks, skills, CLAUDE.md or MCP servers.
  if [ "$cond" = without ]; then
    extra=(--setting-sources project,local --strict-mcp-config --mcp-config '{"mcpServers":{}}')
  fi
  workspace "$ws" "$cond"
  local start=$SECONDS status=0
  (cd "$ws" && perl -e 'alarm shift; exec @ARGV' "$TIME_LIMIT" \
    claude -p "$PROMPT" --model "$MODEL" --effort "$EFFORT" --max-turns "$MAX_TURNS" \
      --permission-mode "$PERM" --output-format stream-json --verbose \
      ${extra[@]+"${extra[@]}"}) \
    > "$OUT/$cond/transcript.jsonl" 2> "$OUT/$cond/stderr.log" || status=$?
  echo "$cond: exit $status after $((SECONDS - start))s"
}

conds=("$@")
[ ${#conds[@]} -eq 0 ] && conds=(with without)
echo "run dir: $OUT"
for c in "${conds[@]}"; do run_one "$c" & done
wait
echo "score with: $HERE/score.sh $OUT"
