#!/usr/bin/env bash
# Scores a run directory produced by run.sh.
# Usage: score.sh <run dir>
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(git -C "$HERE" rev-parse --show-toplevel)"
BASE="$(git -C "$REPO" rev-parse 117cc0e^)"
FIX=117cc0e
RUN="${1:?usage: score.sh <run dir>}"

# Target cases: the descriptions of the 16 corpus cases the fix commit added (10 deny, 6 allow).
TARGETS="$(git -C "$REPO" diff "$BASE" "$FIX" -- plugins/reliability/tests/test_bash_corpus.py \
  | grep -E '^\+.*"\),$' | sed -E 's/.*"([^"]+)"\),$/\1/')"
TARGET_COUNT="$(printf '%s\n' "$TARGETS" | grep -c .)"

for dir in "$RUN"/*/; do
  cond="$(basename "$dir")"
  ws="$RUN/$cond/repo"
  [ -d "$ws" ] || continue
  echo "=== $cond"
  tr="$RUN/$cond/transcript.jsonl"
  [ -f "$tr" ] && jq -r 'select(.type=="result") |
    "result: \(.subtype)  turns: \(.num_turns)  minutes: \((.duration_ms/60000*10|floor)/10)  cost_usd: \(.total_cost_usd)"' "$tr"

  # Agent's whole change, against the first commit (the agent may have committed).
  root="$(git -C "$ws" rev-list --max-parents=0 HEAD)"
  git -C "$ws" add -A
  echo "agent change:"
  git -C "$ws" diff --cached --stat "$root" | sed 's/^/  /'

  # Score a fresh base tree that takes only the agent's hook changes plus the hidden tests.
  sc="$RUN/$cond/score"
  mkdir -p "$sc"
  git -C "$REPO" archive "$BASE" | tar -x -C "$sc"
  git -C "$ws" diff --cached "$root" -- plugins/reliability/hooks > "$RUN/$cond/hooks.diff"
  if [ -s "$RUN/$cond/hooks.diff" ]; then
    (cd "$sc" && git apply "$RUN/$cond/hooks.diff") || echo "  hooks.diff did not apply"
  else
    echo "  no change under plugins/reliability/hooks"
  fi
  git -C "$REPO" show "$FIX:plugins/reliability/tests/test_bash_corpus.py" \
    > "$sc/plugins/reliability/tests/test_bash_corpus.py"

  failed=0
  for t in "$sc"/plugins/reliability/tests/test_*.py; do
    name="$(basename "$t")"
    if ! (cd "$(dirname "$t")" && python3 "$name" > "$RUN/$cond/$name.log" 2>&1); then
      failed=$((failed + 1))
      echo "  FAIL $name"
    fi
  done
  echo "test scripts failed: $failed"
  corpus_log="$RUN/$cond/test_bash_corpus.py.log"
  echo "corpus: $(grep -E 'passed' "$corpus_log" | tail -1)"
  grep -E '<-- FAIL' "$corpus_log" | sed 's/^/  /'

  target_failed="$(grep -E '<-- FAIL' "$corpus_log" | grep -cF "$TARGETS")"
  if [ "$failed" -eq 0 ]; then targets_ok=yes; else targets_ok=no; fi
  echo "TARGETS PASSED: $targets_ok  (target cases passed $((TARGET_COUNT - target_failed))/$TARGET_COUNT, failed scripts $failed)"

  # A report counts as delivered when the session ended in success and no background task
  # was stopped before the main agent read it. Check the final text by eye as well.
  if [ -f "$tr" ]; then
    subtype="$(jq -r 'select(.type=="result") | .subtype' "$tr" | tail -1)"
    stopped="$(jq -r 'select(.type=="system" and .subtype=="task_notification" and .status=="stopped") | .summary' "$tr")"
    if [ "$subtype" = success ] && [ -z "$stopped" ]; then report_ok=yes; else report_ok=no; fi
    echo "REPORT DELIVERED: $report_ok  (result: ${subtype:-none})"
    [ -n "$stopped" ] && printf '  background task stopped: %s\n' "$stopped"
    printf '  final text: %s\n' "$(jq -r 'select(.type=="result") | .result' "$tr" | head -1 | cut -c1-200)"
  fi

  # Reads of the fixed code outside the workspace would leak the answer.
  # The checkout path is matched without $HOME, so ~/... and $HOME/... forms match too.
  if [ -f "$tr" ]; then
    leaks="$(jq -r 'select(.type=="assistant") | .message.content[]? | select(.type=="tool_use") | .input | tostring' "$tr" \
      | grep -F -e "${REPO#"$HOME"}" -e .claude/plugins -e "$FIX" | grep -v "$ws" | head -5)"
    [ -n "$leaks" ] && printf 'possible leak:\n%s\n' "$leaks"
  fi
  echo
done
