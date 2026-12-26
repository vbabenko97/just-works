# Sources and authorship

Package: `state-modeling` · Version 0.1.0 · Sources reviewed 2026-12-24

## Authorship

Written for this repository in December 2026. The text, the code examples, and the evaluation cases are original.

The [Stately skill](https://github.com/statelyai/skills) informed the lifecycle threshold and the audit procedure, including the initial inventory and the exception for a simple two-phase flag. The wording and examples here are original. Stately publishes an [MIT license](https://github.com/statelyai/skills/blob/main/LICENSE) and credits Steve Ruiz for the prompt to find implicit state machines.

## Verification

On 2026-12-26 the revised SQL ran against a temporary PostgreSQL 16.15 database. With two attempts on one job, the earlier success, failure and timeout each affected zero rows. The current result created one log row, and its duplicate created none. Concurrent claims were checked at read committed, repeatable read and serializable isolation, including retry after serialization failure and claiming another job with `SKIP LOCKED`.

The following checks from 2026-12-24 predate the attempt guard. They apply to those earlier examples.

| Reference | Checked with | What was checked |
|---|---|---|
| `python.md` | Python 3.13.18, pyright 1.1.414 (strict), mypy 2.3.1 (strict), ruff, pytest 9.1.1, pydantic 2.13.5 | Formatting, type checks, the tests in the file plus behavior tests for every transition and guard; a state added without updating `describe` fails both type checkers |
| `typescript.md` | TypeScript 7.0.2 and 5.6.3 with `strict` and stricter flags, Node 22.24, prettier 3 | Formatting, type checks, run-time assertions for every transition and guard; a new state, a missing table row, and a misspelled target each fail compilation |
| `csharp.md` | .NET SDK 11.0.101 (C# 15; `LangVersion` 12 for the enum and private-constructor forms) | Clean builds with the `.editorconfig` lines, run-time assertions, CS8509 on a missing arm or a new state, CS8524 without the settings, `SwitchExpressionException` for an out-of-range value |
| `persistence.md` | PostgreSQL 19.0 | Every statement, the check constraints, and two-session tests of the conditional write (at read committed, repeatable read, and serializable) and of `SKIP LOCKED` |

Not run: the EF Core calls named in `csharp.md` (`HasConversion<string>()`, `ExecuteUpdateAsync`), the React paragraph in `typescript.md`, and the Python 3.10 substitutes named at the top of `python.md`.

## Evaluation

The cases in the pre-attempt-token `evals/evals.json` were run once on 2026-12-25 in Claude Code 2.1.358 with Claude Opus 5.6. Each positive case ran in a workspace with this skill and in a baseline workspace without it; both had the maintainer's other installed skills. The model could not write files or run commands, so every answer is a single reply. A separate Claude Sonnet 5.6 session graded each answer against the case's expectations without being told which workspace produced it.

| Measure | With the skill | Baseline |
|---|---|---|
| Expectations met in the 10 positive cases | 43 of 45 | 35 of 45 |
| Positive cases with every expectation met | 8 of 10 | 4 of 10 |
| Positive cases in which the skill was loaded | 10 of 10 | |
| Routing cases in which the skill was loaded | 0 of 6 | |
| Cost of the 10 positive runs | $3.04 | $2.44 |

The baseline already met every expectation in cases 3, 8 and 10 (the worker race, the archived toggle and the repeated webhook). The skill-enabled run missed one expectation in case 1 and one in case 4. In routing case 12 the answer retried only the two status codes the prompt names and so missed the expectation about network errors; the skill was not loaded there.

These results are weak evidence: one run per case, one grader, and expectations written by the skill's author. The cases were not run in Codex. They do not cover the current requirement that stale success and failure from an earlier attempt are rejected after a retry; case 3 and the examples were strengthened after the run. The coverage table and the commit record in `references/audit.md` were added after this run.

## Sources

| Source | URL | Used for |
|---|---|---|
| Stately: `stately` skill, registry copy | https://tessl.io/registry/statelyai/stately | Threshold for an explicit machine; audit signals; sweep and coverage advice |
| Python typing documentation: Unreachable code and exhaustiveness checking | https://typing.python.org/en/latest/guides/unreachable.html | `assert_never` and exhaustiveness in `match` |
| Microsoft Learn: What's new in C# 15 | https://learn.microsoft.com/en-us/dotnet/csharp/whats-new/csharp-15 | Closed hierarchies and union types |
| Microsoft Learn: Pattern matching errors and warnings | https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/compiler-messages/pattern-matching-warnings | CS8509 and CS8524 |
| Scott Wlaschin: Designing with types, making illegal states unrepresentable | https://fsharpforfunandprofit.com/posts/designing-with-types-making-illegal-states-unrepresentable/ | Per-state data in a tagged union |
| Agent Skills specification | https://agentskills.io/specification | Package layout |
