# Parity map: the frozen 318 against their plugin equivalents

Every frozen check is accounted for under one of four labels.

| label | meaning |
|---|---|
**ported** | the same cases, individually, against the plugin |
**equivalent or replaced** | a named plugin check exercising the same failure mode — consolidated, or asserted against the plugin manifest instead of the project's wiring |
**retained** | the project-local component still exists, so the project check stays |
**retired** | deliberately dropped, and the behaviour is genuinely gone |

Totals: 318 frozen checks → **121 ported, 163 equivalent or replaced, 28 retained,
6 retired**.

Only 6 checks are retired. An earlier version of this table counted 39, folding in the
33 project-wiring assertions — that was wrong. A check whose failure mode is still
asserted, against a different configuration file, has been *replaced*, not dropped.
Calling it retired overstated what the cutover gave up by more than a factor of six,
and in the one direction that matters: it made lost coverage look acceptable.

Retained fell from 37 to 28 when the cutover completed. Nine checks in
`test_maintenance_auth.py` drove the project's own hook files, so they went when those
files were deleted; they were already ported to the plugin's `test_auth.py` and are
counted there.

## test_guard_bash.py — 112 → **ported**, verbatim

`plugins/reliability/tests/test_bash_corpus.py`, 112/112, all 65 MUST_DENY and 47
MUST_ALLOW cases copied case by case, including the three historical false positives:
the loop variable named `ln`, the word `patch` appearing as search data, and the
unexpanded `$CLAUDE_PROJECT_DIR` in a script path that must *stay* refused.

One ported case has changed sides since: `rm -rf /tmp/jw-fix` moved from MUST_DENY to
MUST_ALLOW when recursive removal of a folder named in full under `/tmp` became allowed.
The ported must-deny cases that used `rm -rf /tmp/x` as their dangerous command use
`rm -rf build` instead, so they still test what they were written for.

**Text that is not a command (observed 2026-09-26 to 2026-12-24, the same class as
`patch`).** A pattern matched against the raw command text finds commands where there are
none: `install` in the path `tests/install/*.py`, `|sh -c` in a `grep` pattern,
`for … in` in a commit message, a Python program in a here-document. It also misses a
command that stands behind `(`, `then` or `timeout 60`. `plugins/reliability/hooks/shell.py`
therefore lists the simple commands of a command line by structure. Quoted text is opaque
there, a here-document belongs to the command that reads it, and commands inside
substitutions, subshells, loops, conditions and functions are listed like any other. So
are the commands in a program for a shell: `bash -c '...'`, `ssh host '...'`, or a script
that the same command line writes and runs. `rules.py` judges what is listed:

- `destructive_operation` matches `DESTRUCTIVE` against the command line without the
  arguments of commands that run nothing they are given (`TEXT_ARGUMENTS`, `GIT_TEXT`).
  Where their output goes stays visible, so `| sh` and `> /dev/disk2` still match. Printed
  text and here-documents count when another command may run them: it gets them through a
  pipe, a substitution or a file, and is not in `READS_DATA`.
- `unbounded_targets` looks only at what a command overwrites: the arguments of
  `OVERWRITERS`, `GIT_OVERWRITERS` and in-place `sed` or `perl`, and the target of a
  redirect. A variable is known when the command line gives it one value and that value is
  a literal or a single result such as `$(mktemp -d)`. After `cd` to a directory that is
  not known, a relative target is not known either (`with_places`). git expands a quoted
  pathspec such as `'*.log'` itself, so quoting does not excuse a glob there.
- The protected paths are also compared with the paths a command names indirectly, after
  `cd ~/.claude`, or as in `cp a/settings.json ~/.claude/` (`with_implied_paths`).
- `removes_temp_trees` exempts one recursive removal from `DESTRUCTIVE`: `rm -r` whose
  every target is a path below `/tmp` spelled out on the command line. A target with a
  glob, `..`, `~` or a variable that the line does not set to a literal fails the check,
  and so does one that leaves `/tmp` once symbolic links are resolved
  (`named_temp_path`). The exemption holds only for a local command at the top level of
  the line: in a loop, a substitution, a subshell, a program for another shell or behind
  `ssh` the removal is refused as before. `/tmp` itself is not a target the exemption
  covers.
- `inline_verdict` returns `WRITES` for a `python -c` program whose only matches in
  `INLINE_SIDE_EFFECT` are file writes (`INLINE_WRITE`: `open` in a write mode,
  `write_text`, `write_bytes`, `writelines`, `mkdir`, `makedirs`) and which names no
  protected configuration. `engine.decide_bash` allows it in a repository without a
  policy and refuses it under a policy, attributed to the policy layer. Deleting,
  moving, copying, starting a process and network calls keep the universal denial, and
  so does every `node -e` program with a recognised side effect. `INLINE_OTHER_EFFECT`
  checks the complete program, including calls inside file arguments. A write combined
  with a detected process launch, network call, permission change or link creation
  stays forbidden in both policy states. See `test_optional_policy.py` and `test_observe.py`.
  This is a classification of recognised text, not a sandbox.

`shell.steps` raises `Unclear` for syntax it does not follow, such as `case`, an array or
a zsh glob qualifier (`*(e:'...':)` runs code). The patterns then match the raw text, and
the parts of the line between separators that can be read are also judged by structure
(`readable_steps`). `test_bash_corpus.py` and `test_optional_policy.py` hold the refused
commands next to their dangerous neighbours, and `test_shell.py` checks the reading itself.

**Also observed 2026-09-26, policy layer.** A session judges every command by its own
project's policy: `guard_bash.py:53-54` takes the project from `CLAUDE_PROJECT_DIR`,
the policy is loaded from it (`engine.py:46`), and a `cd` inside the command is not
followed. From a just-works session, commands run in another repository are held to
this repository's policy. That fails closed — following a `cd` would let a command
step outside the policy — so work on another repository from a session opened there.
Inside that behaviour sits one defect: `deno` is listed as an interpreter
(`INTERPRETERS` in `rules.py`) and only `run` is skipped before the script argument
(`classify_segment` in `policy.py`), so `deno fmt`, `deno lint` and `deno check`, which execute
nothing, are refused as the unreviewed scripts `fmt`, `lint` and `check`. `deno test`
executes local code and is refused correctly. Recorded only; the rules are unchanged.

The fixture mirrors this repository's policy — a valid manifest and an allowlist
pinning the same reviewed scripts by hash — because that is the configuration the
original verdicts were recorded under.

Porting it found a real defect: `python3 -m pip install ./local` had become an allow,
because the installer-module case was dropped when the policy layer was written.
Class-level coverage did not catch that; the individual case did.

## test_script_indirection.py — 55 → **equivalent**, with one retirement

Verdicts depend on allowlist membership and content hash, and both are exercised:

| frozen behaviour | plugin equivalent |
|---|---|
| unreviewed script denied, by every route (`bash`, `sh`, `./x`, `python3`, `node`, `source`, `.`, `env bash`, `bash -c`) | `test_bash_corpus` — 9 route cases |
| pinned script allowed while the hash matches | `test_bash_corpus` (4 pinned scripts), `test_policy_states` "pinned script allowed" |
| pinned script denied once edited | `test_policy_states` "unpinned script denied", `test_auth` hash-mismatch path |
| script outside the project denied | `test_policy_states`, `test_bash_corpus` (`git apply /tmp/fix.diff`) |
| variable-derived path denied | `test_bash_corpus` — 3 cases |
| missing allowlist denies everything | `test_policy_states` — absent and invalid manifests |

**Retired, 6 checks:** the *git-state labels* — "untracked", "modified relative to
git", "tracked and unmodified". No verdict depends on them; `git_state()` is called
only to build the denial message. The plugin's reason names the allowlist and the
pinned-versus-actual hash instead, which is the actionable part. Running `git` on the
deny path also costs two subprocesses per refusal.

## test_protected_paths.py — 45 → **equivalent**

| frozen behaviour | plugin equivalent |
|---|---|
| Write/Edit/MultiEdit/NotebookEdit on protected paths denied | `test_monotonic` — 5 project paths × Edit, 3 home paths × Write; `test_policy_states` — 4 tools under an invalid manifest |
| Bash routes to the same files denied (`cp`, `sed -i`, `install`, redirect, `git checkout`) | `test_bash_corpus` — 3 cases; `test_monotonic` — 7 protected routes × 3 states |
| reading them stays allowed | `test_bash_corpus` — `cat`, `grep`, `git diff`, `git add` on the guard |
| an authorization permits exactly the listed operation | `test_auth` — 34 checks |
| symlink to a protected path resolved and denied | `test_monotonic` |

Broader than the original in two ways: the plugin protects `~/.claude` as well as the
project copy, and it protects the manifest and allowlist at fixed paths so they cannot
be deleted to drop enforcement.

Codex supplies `apply_patch` and the patch text in `tool_input.command` (see
[the Codex hook payload](https://developers.openai.com/codex/hooks/) and the
[0.180.0 patch handler](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/tools/handlers/apply_patch.rs#L351-L355)).
`guard_common.patch_paths` collects added, deleted, updated and moved paths, including
both ends of a move. One unknown or forbidden target blocks the whole patch. The
existing maintenance grant for a named Claude edit does not authorise a Codex patch.
File edits check the directory entry, its parent after resolving symlinks and
the final destination. When only the spelling differs, the guard compares
filesystem entries, including the protected prefix of a directory. For a new
path it checks case sensitivity using an existing ancestor.
`test_apply_patch.py` covers the payload, path classification, receipts and failures.

When `CLAUDE_PROJECT_DIR` is absent, hooks look from the working directory up to
the first policy manifest or Git root. Relative edit targets still resolve from
the tool's working directory. This keeps policy and receipt checks consistent
in a repository subdirectory.

## test_plan_apply_drift.py — 10 → **retained**

`scripts/verify/bulk_mutate.py` stays project-local; it is owner tooling, not
enforcement, and nothing in the plugin replaces plan/apply drift detection. The suite
stays exactly as it is and keeps passing.

## test_maintenance_auth.py — 27 → **ported** to `test_auth.py` (34), and **partially retained** (18 of 27)

Ported: every binding broken in turn — no authorization, malformed, missing keys,
unknown scope, expired, wrong repository, wrong commit, wrong tool, wrong path, budget
exhausted, unreadable ledger, and the invariant that an active authorization never
relaxes the Bash gate. Added: the global scope, revision binding, and the issuer's own
input validation.

Retained, 18: everything calling `maintenance_auth.check()` directly. That module stays
in the project because `bulk_mutate.py` reads it, so the suite still covers a live
component.

Dropped from the project side at the cutover, 9 — these drove hook files that no longer
exist, and each is covered by the plugin check named beside it:

| dropped project check | ran through | plugin equivalent |
|---|---|---|
| authorized Edit is allowed by the hook | `guard_protected_paths.py` | `test_auth` — authorized-path allow |
| unlisted protected path still denied | `guard_protected_paths.py` | `test_auth`, `test_monotonic` |
| partly-authorized batch refused whole | `guard_protected_paths.py` | `test_auth` — MultiEdit all-or-nothing |
| recursive rm still denied | `guard_destructive_bash.py` | `test_auth` — authorization never relaxes the Bash gate |
| unreviewed script still denied | `guard_destructive_bash.py` | same |
| force push still denied | `guard_destructive_bash.py` | same |
| redirect over an authorized path still denied | `guard_destructive_bash.py` | same |
| `cp` over an authorized path still denied | `guard_destructive_bash.py` | same |
| opaque `git apply` payload still denied | `guard_destructive_bash.py` | same |

The invariant those six protected — that a maintenance authorization is a door for
file edits and never an amnesty for Bash — is the one the plugin asserts structurally:
`guard_bash.py` does not import the authorization reader at all.

## test_hook_gate.py — 17 → **ported** to `test_gate.py` (25)

All 17 failure modes — syntax error, import error, missing file, exit 1, exit 127,
malformed JSON, unexpected stdout, silence, `ask`, wrong event, unknown decision,
timeout — plus the gate itself broken in four ways, the launcher missing or
unparseable, and a latency assertion that did not exist before and immediately caught
the watchdog defect.

## test_subagent_receipts.py — 20 → **ported** to `test_receipts.py` (28)

All 20 — issue and verify, absent, wrong session, wrong agent, wrong type, wrong
contract version, future-dated, stale, malformed, main-session exemption — plus the
three policy states, delivery through the real hook, and two new checks that receipts
are written under the plugin data directory and *not* into the repository.

## test_configured_gate.py — 32 → **equivalent** in `test_manifest_commands.py` (29)

Same design: command strings read verbatim from the manifest, run through a shell
against a sabotaged replica, with a pristine control and live probes. Same nine
sabotages. **Consolidated 32 → 29:** the frozen version ran every sabotage against
three configured matchers where two now exist, so 9×3 became 9×2, and the freed budget
went to two guard-specific sabotages and four live probes against the installed cache.
No failure mode was dropped.

**Retired, 33 checks across the suite family:** everything asserting the *project*
wiring specifically — `$CLAUDE_PROJECT_DIR/scripts/hooks/run_gate.sh` resolving,
`--receipt-only` as a separate matcher, the `*` matcher being third. Those describe a
configuration that Stage 3 removes. The behaviour they protected — that the outermost
configured command fails closed — is asserted against the plugin manifest instead.

## Retirement summary

| retired | count | why |
|---|---|---|
| git-state labels in denial messages | 6 | no verdict depends on them; message detail only |

Six, and no more. `git_state()` was called only to build a denial message — "untracked",
"modified relative to git", "tracked and unmodified" — and no verdict ever read it. The
plugin's reason names the allowlist and the pinned-versus-actual hash instead, which is
the actionable part, and it saves two subprocesses on every refusal. This is the one
place where a behaviour was dropped rather than moved.

### Replaced, not retired: the 33 project-wiring assertions

These assert the project's hook wiring — `$CLAUDE_PROJECT_DIR/scripts/hooks/run_gate.sh`
resolving, `--receipt-only` as its own matcher, the `*` matcher being third. Stage 3
removed that configuration, so the assertions cannot run as written. The property they
existed to protect is not the wiring; it is that **the outermost configured command
fails closed**, and that is asserted against the plugin manifest by
`test_manifest_commands.py` — the same nine sabotages, read verbatim out of
`hooks.json`, run against a sabotaged replica.

They are counted under *equivalent or replaced* for that reason. Counting them as
retired implied 39 checks' worth of coverage had been abandoned when the real figure is
6, which is the kind of error that makes a migration look cheaper than it was.

## After the cutover: what is left in this repository

| file | frozen cases | outcome |
|---|---:|---|
| `test_guard_bash.py` | 112 | deleted — ported verbatim to `test_bash_corpus.py` |
| `test_script_indirection.py` | 55 | deleted — 49 equivalent, 6 retired |
| `test_protected_paths.py` | 45 | deleted — equivalent |
| `test_hook_gate.py` | 17 | deleted — ported to `test_gate.py` |
| `test_subagent_receipts.py` | 20 | deleted — ported to `test_receipts.py` |
| `test_configured_gate.py` | 32 | deleted — equivalent in `test_manifest_commands.py` |
| `test_maintenance_auth.py` | 27 | **kept, trimmed to 18** |
| `test_plan_apply_drift.py` | 10 | **kept whole, 10/10** |

`fixtures/make_fixtures.sh` was deleted with them: it built fixtures for
`test_guard_bash.py` and `test_script_indirection.py` and had no other consumer.

Added after the cutover, outside the frozen 318 because it covers code that did not
exist when the total was frozen:

| file | cases | covers |
|---|---:|---|
| `test_owner_policy.py` | 52 | `scripts/verify/repo_policy.py`, and `bulk_mutate.py` consulting it in both phases |

That module exists because removing `.claude/hooks/reliability_paths.py` broke
`bulk_mutate.py`, which had imported it. Its universal tuples are duplicated from the
plugin's `hooks/rules.py` — an owner tool must keep working with the plugin absent,
disabled or mid-update — so the suite parses the plugin source and fails on drift.

Every deleted file was removed from `.claude/allowed-scripts.json` in the same commit.
A pin naming a file that no longer exists is not merely stale — `script_verdict`
reports "allowlisted script cannot be read", which reads like tampering rather than
like a tidy-up.
