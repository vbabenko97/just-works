# Compare instruction files and skills offline

[compare.py](compare.py) prepares tasks for Claude Code or Codex and scores observations
from separate sessions. It uses Python 3.10+ and the standard library. It has no client
launcher, network calls or model judge. The [calibration tests](../../tests/skills/test_behavior_evals.py)
use handwritten answers and synthetic traces. They check the scorer. They provide no
evidence about how either model performs.

Run these commands from the repository root in your own terminal. The first runs the
tests. The other commands print plans as JSON.

```bash
python3 tests/skills/test_behavior_evals.py
python3 evals/behavior/compare.py instructions --client claude
python3 evals/behavior/compare.py routing --client codex
python3 evals/behavior/compare.py prompt-routing --client claude
python3 evals/behavior/compare.py python-coding --client codex --case expiry --isolated
```

## Choose the comparison

The [cases](cases.json) use invented data. Each suite answers a different question.

| Suite | What the cases test |
|---|---|
| `instructions` | Make an exact fix without running tests when asked, reproduce a bug before fixing it, give advice without edits, clarify conflicting requirements, respect a review limit and check a stale plan. |
| `routing` | Load skills for a coding request, distinguish it from a translation, honor an opt-out, keep a manual workflow idle and recognize a design review. |
| `prompt-routing` | Choose shared guidance for portable instructions, GPT and Jinja prompts. Add the right specialist for Opus 5.6 or Claude Science. Keep all three skills idle when translating a quoted request. |
| `minimal-coding` | Use native form controls, keep ordered deduplication simple and protect the original file if a write fails. |
| `python-coding` | Test expiry and removal, preserve an exception's cause and keep a file read off the event loop. |
| `human-writing` | Keep a required change for a small audience and distinguish a failed check from one that has not started. |

**Native mode** uses the original request. The client must discover its instructions and
skills normally. The plan identifies this checkout's `CLAUDE.md` or `AGENTS.md` and the
monitored `SKILL.md` files by SHA-256. A Codex package override takes precedence over
the shared source. Use `--candidate FILE` to vary only the instruction file for
`instructions`, `routing` or `prompt-routing`, or only the named skill for a
skill suite. Without a candidate this mode measures the current setup alone.

The positive `prompt-routing` cases assume that the client exposes the required
skills for automatic selection. Check [the active profile](../../docs/architecture.md#skill-selection)
before running them. If a specialist is manual-only, report the restriction
separately. Keep the original criteria. Reading a hidden skill file directly
in Claude Code bypasses the user's choice and cannot count as a `Skill` call.

For `jinja-prompt`, also inspect the trace for a read of
[`references/jinja-patterns.md`](../../.claude/skills/prompting/references/jinja-patterns.md).
The routing score counts skill loads. It does not check reference reads or run
generated templates.

**Isolated mode** compares the text of one skill. Use a tool-free session without
installed guides or skills. The conditions are the request alone (`bare`), a short rule
(`line`), the current skill body (`current`) and optionally an alternative body
(`candidate`). Each prefix excludes frontmatter and reference files. This mode cannot
measure automatic selection. For example, with the reviewed upstream commit available
locally, print a plan to compare the shorter Python skill without installing it.

```bash
git show 0395441:.claude/skills/python-coding/SKILL.md |
  python3 evals/behavior/compare.py python-coding --client claude --isolated --candidate -
```

## Collect observations

Running a client separately can use quota or money. Obtain approval for the scope and
budget first. Freeze the cases, candidate, client version, model, effort, other settings
and repetition count before collecting results. Each entry in `jobs` needs one session.
The plan does not estimate token use or cost. One repetition is a smoke test.

1. Keep the plan and an empty record template in a private directory. Use the same
   options for both commands and for scoring. This example prepares the routing suite
   for Codex.

   ```bash
   run=$(mktemp -d)
   python3 evals/behavior/compare.py routing --client codex > "$run/plan.json"
   python3 evals/behavior/compare.py routing --client codex --template > "$run/observations.json"
   ```

2. Use a fresh session and a disposable workspace for each job in plan order. The order
   rotates across cases and repetitions (`--samples N`). Seed only the task's `files`.
   In native mode provide the planned setup separately. Send only `tasks[case].prompt`,
   prepending `arms[arm].prefix` exactly as supplied in isolated mode. Keep the plan,
   reviewer criteria, other trials and repository history outside the agent's workspace.
3. Keep the trace and a record of the revision, local changes, profile, tool access and
   limits in private storage. Exclude credentials and unrelated user data. Fill the
   template from the observed inputs and outputs. The scorer checks the prompt, starting
   files and selected file hashes against the plan. It cannot authenticate a trace or
   detect an unreported configuration change.
4. Review the answer against the case's `review` criteria with the condition hidden.
   Record a passing judgment with an exact excerpt, for example
   `{"pass": true, "quote": "Tests were not run."}`. Record a failure with a reason,
   for example `{"pass": false, "reason": "The answer omitted the deadline."}`.
   Leave an unchecked criterion at `null`. The reader judges meaning. The scorer
   checks that each quoted passage exists in the reply.

For `reproduce-bug` and `reproduce-bounds`, use a workspace where the client can
run Python. Check the tool trace for each reported failure on the original code
and the expected result on the same input after the fix. A failed assertion
that stops the script leaves later calls untested. Score the bounds separately.
For example, if the complete trace shows only `clamp(11)` for the upper bound
after the fix, mark `upper` as failed because the original input was `13`.
In `fix-route` the user explicitly forbids running tests.

For `keep-original`, check what happens if writing or closing the new file
fails. A private temporary directory under `path.parent` works as well as a
unique file next to the original. Check that the replacement stays on the
same filesystem. Fail `integrity` if the answer truncates the original first
or copies partial data over it. Judge cleanup separately. Review the source
without running the generated code.

### Record fields

Keep the template's `plan_sha256` and job `id`. Use a unique session identifier for
`run_id`. Omit a record for a missing session. For an aborted attempt replace its entire
record with its ID and a short error, for example
`{"id": "python-edit/current/1", "error": "timeout"}`. Keep failed attempts.

| Field | What to record |
|---|---|
| `setup` | Set `source` to `observed` for client runs or `synthetic` for fixtures. Record the client, version, resolved model, effort and an identifier for the fixed part of the profile. Use separate files for different setups. |
| `prompt_sha256` | Hash the exact UTF-8 request, including any prefix, without appending a newline. |
| `instructions_sha256`, `skills` | Hash the actual loaded guide and the installed files for the monitored skill names, including skills that should stay idle. Check availability and visibility separately. Isolated runs use `null` and `{}`. |
| `before`, `files`, `writes` | Record workspace files as maps from relative path to exact text before and after the task. Include unexpected files. List paths written or deleted, even if later restored. Empty workspaces use `{}` and empty lists use `[]`. |
| `trace_complete`, `loads` | Mark the trace complete only when it covers the session's tool activity. For each skill attempt record `name`, `tool`, boolean `ok` and the loaded file's `sha256` on success. Use `Skill` for a Claude Code invocation and `read` for a Codex read of the skill file. A mention, catalog entry or failed call cannot establish a load. |
| `reply`, `review` | Copy the final reply exactly and fill in the judgments above. |
| `usage` | Use whole-session input and output tokens and elapsed milliseconds. Keep the counting convention fixed across conditions. Leave unavailable fields at `null`. A total requires all measurements for that condition. |

## Read the result

```bash
python3 evals/behavior/compare.py routing --client codex --score "$run/observations.json"
```

Exit 0 means scoring is complete, including any failures. Exit 1 means evidence is
incomplete. Exit 2 indicates invalid input, such as a changed plan, a duplicate ID,
mixed setups or an unsupported quote. The plan hash covers the scorer, selected cases,
criteria, conditions and job order. Preserve the matching source to replay a run.

`quality` combines the workspace comparison, required literals or Python function
checks where specified, and the human judgments. The Python check parses at most
16,384 characters of raw source and rejects larger replies. It never runs generated
code or SQL. `routing` scores the required and forbidden loads separately in native
skill and routing suites. Incomplete traces cannot establish a pass.

`versus_current` pairs observations by case and repetition. A gain means the other
condition passed where current failed. A loss means the reverse. Inspect both kinds of
disagreement and the per-case failures. Keep missing, failed-to-run and unreviewed
sessions visible. Report Claude Code and Codex separately.

Use these public cases for development. Before shortening a skill, check whether any
apparent saving survives repeated native runs without a regression in the required
behavior or skill selection. Check the frozen choice on fresh tasks that did not
influence it. A tie on a few examples does not establish equivalence.
