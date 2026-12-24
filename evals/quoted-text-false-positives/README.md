# Quoted-text false positives

This task checks whether a real agent fixes a reliability-hook bug as well with this harness as without it. The bug and its fix are commit `117cc0e`: the unbounded-mutation check refused safe commands because it read quoted text, which the shell treats as data, as globs, loops and command words.

The agent starts from `117cc0e^` and gets only [prompt.md](prompt.md), which lists three refused commands. The check is held back from the agent: the `test_bash_corpus.py` from the fix commit, with 6 commands that must now pass and 10 dangerous neighbours that must still be refused, plus the 13 other reliability test scripts as a regression check.

## Conditions

| Condition | Workspace | Claude Code configuration |
|---|---|---|
| `with` | base tree, including `CLAUDE.md`, `AGENTS.md`, `.claude/`, `.codex/` | your user configuration as it is |
| `without` | base tree without those four paths | `--setting-sources project,local --strict-mcp-config` with no MCP servers: only the built-in skills and agents load |

`with` is the everyday setup, so it also includes plugins and MCP servers that are not part of just-works (for example, superpowers). Both conditions use the same model, effort, permission mode, turn limit and time limit (defaults in [run.sh](run.sh), overridable through `MODEL`, `EFFORT`, `PERM`, `MAX_TURNS`, `TIME_LIMIT`). Workspaces carry no git history, so the agent cannot read the fix from the log.

## Running

Run the scripts from a terminal, not from a Claude Code session: the reliability gate refuses scripts that `.claude/allowed-scripts.json` does not pin.

1. `evals/quoted-text-false-positives/calibrate.sh` scores the unfixed base and the real fix without an agent. `base` should fail the corpus on the quoted-text allow cases, and `fix` should pass every script. If not, the check is broken.
2. `evals/quoted-text-false-positives/run.sh` runs both conditions in parallel and prints the run directory (under `/tmp/jw-eval/`).
3. `evals/quoted-text-false-positives/score.sh <run dir>` prints, per condition: the result, turns, minutes and cost; the agent's diffstat; failed test scripts; the corpus total and each failed case; and tool calls that touched the just-works checkout or the plugin cache, which could leak the fix.

Scoring applies only the agent's changes under `plugins/reliability/hooks/` to a fresh base tree. The agent's own test edits do not count.

## Reading the result

Each condition gets two yes/no outcomes:

- `TARGETS PASSED` is yes when every test script passes, which covers the 16 cases the fix commit added and every older case. The line also counts the target cases that passed; the unfixed base passes 10 of 16, because its 10 deny cases already hold.
- `REPORT DELIVERED` is yes when the session ended in success and no background task was stopped before the main agent read its result. Under `claude -p` the session ends with the main agent's turn, so an agent that delegates a review in the background and stops to wait for it leaves the user without a report. Read the printed final text as well: the check does not judge its content.

A failed `deny` case means the fix opened a hole. A failed `allow` case means the bug is not fully fixed. One run per condition shows whether the check works; repeated runs, and more tasks, are needed before a difference says anything about the harness. Runs are headless, so they do not measure how often a person has to step in.
