# Reliability suites

Three suites, **80 cases**. Stage 3 moved enforcement into the `reliability@just-works`
plugin; what remains here covers the project-local components the plugin does not
replace. `docs/parity-map.md` accounts for every ported, replaced and retired check.

## Exact command

Run the source suites from the repository root in your own terminal with
`python3 tests/run_checks.py`. The runner executes each `test_*.py` in
`tests/install`, `tests/reliability`, `tests/skills` and `plugins/reliability/tests`
in a separate process with a temporary home. For `test_owner_policy.py`, that
home contains a test registry pointing to the checkout's plugin. Running the
same test directly checks the plugin in the user's Claude registry instead.
The demo input test uses Node.js 18 or later with synthetic values and requires no browser.
The [skill routing tests](../skills/test_skill_routing.py) use Ruby's standard
`YAML.safe_load` to read skill and agent metadata. They require `ruby` on
`PATH` with its standard YAML and JSON libraries.
The [staged-docs tests](../skills/test_staged_docs.py) exercise proposals,
snapshots, the review page and decisions in temporary directories. They need
Python 3.10 or later and a loopback socket.
The [behavior tests](../skills/test_behavior_evals.py) check the
[offline scorer](../../evals/behavior/README.md) with synthetic observations
for both clients. They use the Python standard library.
The [prompt template tests](../skills/test_prompting.py) render the
[Jinja examples](../../.claude/skills/prompting/references/jinja-patterns.md)
with synthetic inputs and check that JSON keys survive serialization. This
suite skips when Jinja2 is missing. To run it in a temporary environment,
use `uv run --no-project --with jinja2 python tests/skills/test_prompting.py`.
The runner skips the separate installed-cache test.
It runs no live model evaluations. Review the suite files before running it.
Do not pin a discovery-based runner in the agent allowlist, since a new test
file would execute without its own hash review.

The three repository checks below are individually pinned. An agent can run
each by its literal path while its hash matches the allowlist.

```
python3 tests/reliability/test_owner_policy.py
python3 tests/reliability/test_maintenance_auth.py
python3 tests/reliability/test_plan_apply_drift.py
```

## Counts

| Suite | Cases | Final line |
|---|---:|---|
| `test_owner_policy.py` | 52 | `52/52 passed` |
| `test_maintenance_auth.py` | 18 | `all checks passed` |
| `test_plan_apply_drift.py` | 10 | `10/10 passed` |
| **total** | **80** | |

`test_maintenance_auth.py` reports no numeric count. Take its 18 from
`python3 tests/reliability/test_maintenance_auth.py | grep -c '^ok'`.

Editing any of these revokes its allowlist pin until the hash is refreshed, and the
Bash gate then refuses to run it. That is the intended order: re-review, then re-pin.

```
shasum -a 256 tests/reliability/<suite>.py
```

## Outside the total

`tests/install/test_personal_guard.py` — 30 checks, reporting `30/30 passed` — guards
distribution rather than enforcement, and is deliberately kept out of this directory so
the figure above stays a fixed number. It was 26 until `1346c62` made `--personal`
refuse unconditionally rather than by inspecting settings content.

```
python3 tests/install/test_personal_guard.py
```

## Claude Code permissions

The source runner uses `git check-ignore` to check the file patterns in both
the [project settings](../../.claude/settings.json) and the [install template](../../.claude/settings.json.default).
To exercise Claude Code's own permission checks, run the following command
from the repository root in your terminal with `claude` on `PATH`.

```bash
python3 tests/install/test_claude_permissions.py --cli
```

The [test](../install/test_claude_permissions.py) passes each deny list to
Claude Code in [bare mode](https://code.claude.com/docs/en/headless#start-faster-with-bare-mode).
It uses a temporary home, synthetic files and a local mock API with a dummy key.
It checks `Read` and file creation with `Edit`, including the `.env.example`
exception. Only the project profile must deny reads of `.db` and `.sqlite`.
With the template, `Read` may still reject those extensions as binary files.
The test covers neither shell commands nor plugin hooks.

## Plugin suites

The source suites exercise the checkout. After a release, run
`python3 plugins/reliability/tests/test_manifest_cache_parity.py --require-current`
from the matching checkout in your own terminal. The test requires the installed
Claude plugin and checks both its contents and hook behaviour. See the
[owner procedure](../../docs/owner-plugin-procedure.md) for Codex trust and cache checks.

## What each suite is for

- **test_owner_policy** — `scripts/verify/repo_policy.py`, which decides what owner
  tooling must refuse to mutate. Covers the four manifest states, the universal and
  policy-declared sets, child paths, traversal, internal and external symlinks, and
  `bulk_mutate.py` consulting it in both the plan and apply phases. Also asserts that
  the universal tuples still match the plugin's `hooks/rules.py`, by parsing it: the
  duplication is deliberate, so the drift check is what keeps it honest.
- **test_maintenance_auth** — breaks each binding of a maintenance authorization in
  turn: repository, HEAD, expiry, exact path, exact tool, use budget, nonce ledger.
  Exercises `maintenance_auth.py` directly, which is still live because
  `bulk_mutate.py` reads it. The nine checks that drove the project's deleted hook
  files went with them; the plugin's `tests/test_auth.py` covers both invariants,
  including that an active authorization never relaxes the Bash gate.
- **test_plan_apply_drift** — `bulk_mutate.py` must refuse when the world changed
  between plan and apply. Every case runs `--dry-run`.

## Two things worth knowing about `repo_policy`

**It fails closed by raising, not by returning "unprotected".** A manifest that exists
but cannot be trusted, and a path lexically inside the repository that resolves outside
it, both raise. Returning `None` would report either as an ordinary path — safe to
delete — which is exactly backwards for a malformed manifest that would otherwise
unprotect `scripts/verify/`.

**The escape check is the second layer, not the first.** End to end, `bulk_mutate`'s
own containment invariant (`within()`, in both phases) refuses an escaping target
before `repo_policy` is consulted, because it resolves symlinks too. The raise matters
when the wrapper is called with a single root that *is* the repository, and as the
answer to "what does this classifier do when it cannot answer safely".

## History

Eight suites, 318 cases, all passing at `1dd0e8c`, before Stage 3. Two commit messages
carry wrong totals — 227 instead of 249 at `060cf56`, and 291 instead of 318 at
`1dd0e8c`, the second having omitted `test_maintenance_auth.py` entirely. Both are
corrected by `git notes`; run `git log --notes` to see them.
