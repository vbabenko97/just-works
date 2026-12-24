#!/usr/bin/env bash
# Checks the check: scores the unfixed base ("base") and the real fix ("fix") without running an agent.
# Expected: base fails the corpus on the quoted-text allow cases; fix passes every script.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(git -C "$HERE" rev-parse --show-toplevel)"
OUT="${OUT:-/tmp/jw-eval/calibrate-$(date +%Y%m%d-%H%M%S)}"

make_ws() {
  local dir="$OUT/$1/repo"
  mkdir -p "$dir"
  git -C "$REPO" archive 117cc0e^ | tar -x -C "$dir"
  git -C "$dir" init -q
  git -C "$dir" add -A
  git -C "$dir" -c user.name=eval -c user.email=eval@localhost commit -qm base
}

make_ws base
make_ws fix
git -C "$REPO" diff 117cc0e^ 117cc0e -- plugins/reliability/hooks | (cd "$OUT/fix/repo" && git apply)

"$HERE/score.sh" "$OUT"
