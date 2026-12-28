# Upstream intake ledger

This fork is **independently maintained**. Upstream is a source of fixes, not an authority over
this repo's behaviour. "Commits behind" is not a metric to drive to zero — the metric is
*unreviewed relevant changes*. A reviewed batch with zero imports is a successful outcome.

- `origin` — `github.com/vbabenko97/just-works` (this fork; all work lands here)
- `upstream` — `github.com/Dynokostya/just-works` (never pushed to)

Record every upstream change as **imported / adapted / rejected / deferred** with a reason, so a
deliberate rejection never resurfaces later as an unexplained "behind" count.

## Review snapshot — 2026-09-22

Every count below describes this comparison only. They change as either side commits; they are not
standing properties of the repository.

| Field | Value |
|---|---|
| Fork HEAD compared | `4424d3e29f718ae5fd7875744c0ec09cc2ab4fc9` |
| Upstream HEAD compared | `a31e42c67f0603c3fdb95004e805b4ddb4ab3657` |
| Merge base | `871ed888dfa86b33e3432def51bd2791f06ea259` |
| Divergence at snapshot | 15 upstream-only, 99 fork-only |
| Conflicts in a dry-run merge | 9 — 5 content, 4 modify/delete |
| Files deleted upstream, still present here | 12 |

The 9 conflicts are an **inventory**, not a work queue. Resolving them one by one would amount to
performing the merge; a merge also brings non-conflicting upstream changes that the conflict list
never surfaces. Intake is selective and per-change instead.

Cadence: review weekly, and sooner if a compatibility or security fix appears. Reviewing is not
merging.

## Standing decisions

### Subagent model routing — REJECT upstream's policy

Upstream sets `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` with `CLAUDE_CODE_SUBAGENT_MODEL=opus`, forcing
one model for every subagent and dropping `model:` from agent definitions.

This fork routes per role instead: `/goal` dispatches to `goal-architect` (`claude-fable-5-2`),
`goal-implementer` and `goal-security` (`claude-opus-5-5`), each pinned in frontmatter.

**What is verified:** static inspection of the running 2.1.278 binary on 2026-09-22 shows model
resolution ordered `per-invocation > frontmatter > env > parent`, with the env default consulted
only when no explicit model is set; the binary contains the literal
`Workflow agent model "" ignored: CLAUDE_CODE_SUBAGENT_MODEL_FORCE is set`. Documentation agrees.

**What is NOT verified:** that `/goal` actually routes each role to its intended model at runtime.
No live dispatch has been observed. Rejecting the force flag is a well-founded *policy decision*;
"the three roles really do run on three models here" remains **unproven** until a live run is
inspected.

**Never import `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`.** This fork's `CLAUDE_CODE_SUBAGENT_MODEL=sonnet`
acts as a fallback for unpinned agents and does not override frontmatter.

### Capability deletions — downstream decision wins until deliberately reversed

A capability upstream no longer wants is not evidence this fork no longer wants it. Symmetrically,
an agent deleted here stays deleted even though upstream still maintains it.

The rule: **preserve explicitly wanted downstream capabilities and intentional removals. Revisit
when requirements change, a replacement is verified, or a concrete defect warrants removal — not
because upstream deleted something, and not because its edit date is old.**

All 12 deleted paths, individually accounted for:

| Path | Capability | Disposition | Reason |
|---|---|---|---|
| `.claude/skills/dart-coding/SKILL.md` | Dart language rules | keep | wanted-capability claim on record (see caveat) |
| `.claude/skills/flutter-coding/SKILL.md` | Flutter widget rules | keep | same |
| `.claude/skills/ddd-architecture-python/SKILL.md` | Python DDD patterns | keep | same |
| `.claude/skills/feature-driven-architecture-python/SKILL.md` | Python vertical slices | keep | same |
| `.codex/skills/dart-coding/SKILL.md` | Codex copy | keep | mirrors the `.claude` decision |
| `.codex/skills/flutter-coding/SKILL.md` | Codex copy | keep | mirrors the `.claude` decision |
| `.codex/skills/ddd-architecture-python/SKILL.md` | Codex copy | keep | mirrors the `.claude` decision |
| `.codex/skills/feature-driven-architecture-python/SKILL.md` | Codex copy | keep | mirrors the `.claude` decision |
| `.codex/skills/sprint-estimation/SKILL.md` | Story-point calibration | keep | no affirmative retirement decision |
| `.claude/agents/flutter-code-writer.md` | Flutter writer agent | keep | modified locally; no verified replacement |
| `.codex/agents/flutter-code-writer.toml` | Codex counterpart | keep | mirrors the `.claude` decision |
| `.claude/hooks/rtk-rewrite.sh` | rtk command rewriting | **removed 2026-09-27** — see below | rtk was never installed, so the hook never ran |

**Caveat on provenance.** The "skills I still use" justification originated in a prompt drafted by
the assistant, not in a statement by the maintainer. It has not been confirmed. Last *modification*
dates are the only measured signal, and they measure edits, not invocations:

| Path group | Last modified |
|---|---|
| dart-coding, flutter-coding, ddd-architecture-python, feature-driven-architecture-python, flutter-code-writer | 2026-07-09 (all five — consistent with one bulk addition) |
| `.codex/skills/sprint-estimation` | 2026-08-30 |
| `.claude/hooks/rtk-rewrite.sh` | 2026-04-21 |

A stable skill can run constantly without being edited, so an old date is not evidence of disuse.
Keeping is the safe default for this pass; retirement is a separate decision that needs the
maintainer, not an inference from git history.

Also intentionally absent and staying absent, though upstream still maintains them:
`.claude/agents/ticket-creator.md`, `.codex/agents/ticket-creator.toml`.

Removed by the maintainer on 2026-11-22 and staying absent: `fable-5-1-prompting` and
`gemini-3-8-flash-prompting` from both skill trees, and `glm-5-2-prompting`,
`gpt-image-2-prompting` and `kimi-k-3-prompting` from `.claude/skills/`, the only tree that had
them. An upstream change to one of them, such as to its Fable prompting skill, is not imported. The
removed skills remain in git history before the removal commit.

Removed by the maintainer on 2026-12-24 from both skill trees: this fork's own `opus-5-5-prompting`,
replaced by upstream's `opus-5-6-prompting`, and `predictive-ux-evaluation`, whose method text and
reference files continue unchanged in `design`.

Removed by the maintainer on 2026-12-25: `gpt-6-prompting`, `grok-4-7-prompting` and `caveman` from
both skill trees, and `clean-code-reviewer`, `powerpoint-designer`, `safe-prompt-rewriter`,
`skill-creator` and `mcp-builder` from `.claude/skills/`, the only tree that had them.
`gpt-6-prompting` was written for GPT-6 and predates GPT-6.2 and GPT-6.3 Astra, and the maintainer no
longer uses Grok. In the Claude Code sessions saved from November and December 2026,
`clean-code-reviewer` was loaded three times and the other seven were not loaded. `caveman` overlaps
the `compressed` output style. `skill-creator` and `mcp-builder` were April 2026 copies from
`anthropics/skills`, which maintains both. `prompt-writer` routes only to `opus-5-6-prompting`.
Whether an upstream prompting skill for a newer GPT model is imported later is a separate decision.
The removed skills remain in git history before the removal commit.

The general editing rules from `msca-text-humanizer` live in `human-writing`. The two manual MSCA skills share the 2026 rules in `msca-pf-european-2026`. Keep personal voice profiles and proposal materials outside both distribution trees when merging upstream changes.

### `design` and `hallmark` — separate skills with a stated boundary

`hallmark` (MIT) is installed on the maintainer's machine and is not part of this repository. It
builds new pages and sites, and its own description keeps it off existing designs unless the user names
it. `design` covers the rest: several versions of one UI piece, evaluation, motion, typography, fixes
for a generic look, and mobile feel. The two are not merged, because `hallmark` has its own releases,
themes and lint scripts, and a merged copy would need a manual merge for each release. This fork's
`design/SKILL.md` states the boundary in its description and first section; keep both when importing an
upstream change to that file.

### rtk hook — removed 2026-09-27 (was: preserve; migration deferred)

**Superseded 2026-09-27 by the maintainer: the hook is removed and the native migration is
rejected.** `rtk` was never installed here (`command -v rtk` finds nothing), so the hook printed a
warning on every Bash call and saved nothing. It also works against this repo's reliability
model: it answers `permissionDecision: "allow"`, swaps in a rewritten command through
`updatedInput` after the reliability gate has judged the original, and hands the agent filtered
output instead of what the tool printed. Removed together: the `PreToolUse` entry in
`.claude/settings.json`, `.claude/hooks/rtk-rewrite.sh`, and the README instructions.
`~/.claude/hooks/rtk-rewrite.sh` stays until the project copies of `settings.json` that still call
it are cleaned up. Bringing rtk back is a new decision that starts with measuring what it saves here.

Historical rationale from 2026-09-22 (superseded by the removal above):

Upstream `2766626` and `9a4e396` replace the `rtk-rewrite.sh` shell hook with a native
`rtk hook claude` invocation. This is a plausible upstream improvement, not proof that the local
wrapper can safely disappear.

`.claude/settings.json` invokes the script by path in a `PreToolUse` hook, so the settings entry,
the installed hook, installer behaviour and any trust approval must move together. A git commit
alone does not coordinate a live settings file outside the repository.

**Decision at that time: keep the existing hook.** The proposed migration required checking the
installed rtk version and comparing the local script's behaviour with the native hook. Acceptance
had to cover rewritten and non-rewritten commands, argument and failure-behaviour preservation,
and continued operation of the protection mechanism. No automatic trust re-pinning.

### `.codex/` ownership — installation baseline, and a live project layer

Corrects an earlier mistaken conclusion, including the reasoning recorded in commit `4424d3e`.

`.codex/config.toml` serves two distinct roles:

1. **Installation baseline.** `install.sh` and `bin/cli.mjs` install
   `.codex/{agents,prompts,hooks.json,config.toml}` into `~/.codex/`, choosing `.default` or
   personal variants. [Skills](#skill-distribution) go to `~/.agents/skills`. The tracked file is a *baseline
   for installation*, **not** a mirror of the live file and not a target to make identical.
2. **Live project layer.** Codex reads this repo's `.codex/config.toml` as a trusted project layer
   when run here. Demonstrated 2026-09-22: `codex mcp list` from this repo lists `playwright`
   (defined only in the tracked file); the same command from `/tmp` does not. The gate is
   `trust_level = "trusted"` for this path in `~/.codex/config.toml`.

`CODEX_HOME` being unset does **not** make the tracked tree inert — that variable only selects where
the *user*-level config lives, independently of the project layer.

**Correction to `4424d3e`.** Its message states the `codex_hooks` → `hooks` rename "has no runtime
effect until the templates are synced across". That reasoning is wrong: the file is loaded as a
project layer for Codex sessions started in this repo, so the rename **can** take effect without any
sync. What was demonstrated is the *loading mechanism* (via the `playwright` control test); no
behavioural change from the rename itself was observed. Potential impact, not measured impact.

**Whole-file replacement is prohibited in this pass.** The live `~/.codex/config.toml` carries
machine-local configuration and state — 40+ `[projects.*]` trust entries, `[hooks.state.*]`, plugin
enablement, desktop theme — none of it present in the 5-section tracked baseline. The installer
already protects this (`install_config_file:325-328` keeps an existing file). `--replace-config`
bypasses that guard and would destroy the state; do not pass it unless that is the intent.

**Unresolved:** the tracked baseline defines `[mcp_servers.playwright]` and the live file does not.
This difference has **not** been classified as intentional or accidental, and nothing was changed.
Whole-file divergence between baseline and live is expected; *this particular difference* is
unexamined. Resolve it only if a desired behaviour requires it — and then by a targeted, reviewed
change to that one setting, never by replacing the file.

This section settles `config.toml` only. How the repo's agents, skills and hooks are installed and
loaded is not decided here.

Never point `CODEX_HOME` at the working tree — it also governs auth and multi-GB session/log
databases.

### Operational limits

Commit `d92d6fe` (2026-09-22) set `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1` and
`CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS=2` in `.claude/settings.json`. On 2026-12-11 the concurrency
value was raised to `5`, after two sessions in this repository (2026-11-11 and 2026-11-26) had 15
subagent launches refused with `Concurrent subagent limit reached`. These are the tracked project
values, not a measurement of a running session — Claude Code merges several settings scopes and
the inherited environment. The global install template, `settings.json.default`, sets neither cap.
The 2026-09-22 review recorded documented defaults of depth 3 and concurrency 20.

Both variables are read by the 2.1.280 binary, each with a user-facing refusal message. The depth
variable sits beside `maxSubagentSpawnDepthFromGrowthBook`, so when it is unset the effective depth
can be supplied by remote configuration — an argument for setting it explicitly rather than relying
on a documented default.

`/goal` dispatches from the main conversation (its `SKILL.md` declares no `context:` key), so its
specialists sit at depth 1 and the configured depth-1 cap permits those direct dispatches.

These are concurrency and nesting controls, **not** a spend guarantee: `/goal`'s "at most four
delegated calls" is an instruction to the model rather than an enforced counter, there is no total
session spawn limit, the concurrency limit has documented exceptions, and no cap spans Claude and
Codex together.

### Settings keys — unrecognised key corrected

Before `d92d6fe`, the 2026-09-22 check against the 2.1.280 binary and the declared schema
(`json.schemastore.org/claude-code-settings.json`, 142 top-level properties) identified one
unrecognised key among the 15 top-level keys then in `.claude/settings.json`:

| Key | Status | Evidence |
|---|---|---|
| `maxSkillDescriptionChars` | **not a setting** | absent from the schema; zero occurrences in the binary |
| `skillListingMaxDescChars` | the real key | schema-present (`integer`, `default: 1536`); binary reads `Ye().skillListingMaxDescChars ?? 1536` |
| `awaySummaryEnabled` | valid — keep | schema-present (`boolean`, `default: true`); 11 occurrences in the binary |
| `skillListingBudgetFraction` | valid | schema-present (`number`, max 1, `default: 0.01`); `0.05` is in range |

The old `maxSkillDescriptionChars: 2048` had no effect, leaving the per-skill description cap at
the 1536 default. The schema sets `additionalProperties: true`, which is why validation never flagged it.

**Applied in `d92d6fe` (2026-09-22):** renamed the key to `skillListingMaxDescChars: 2048` and added
depth `1` and concurrency `2` to the existing `env` object. Rechecked the tracked JSON on 2026-09-27:
the new value and both caps are present, and the old key is absent. A session restart and live
enforcement of the caps have not been verified here.

### Supported surfaces

`/goal`'s Opus 5.5 roles require Claude Code 2.1.280+. The terminal CLI meets this; the editor
extension bundles its own pinned 2.1.278 binary. No behavioural difference was found between the two
binaries for model resolution — the argument for treating the terminal as the supported surface is
future drift on a pinned host, not a present defect.

### Codex bridge

Stays disabled (`backend_enabled: false`) until its protocol assumptions are validated against a
real run and sending this repo's code to a second provider is explicitly authorised. Provider and
auth configuration unchanged.

### `ticket-writing` layout — rare sections in `references/`

This fork's `ticket-writing` keeps the User Story, Bug and tracker rules in `SKILL.md` and moves the
rest into `references/`, so that the file loaded on every call is smaller: the full Spike and
Discovery guidance (`spike-and-discovery.md`), the Definition of Ready (`definition-of-ready.md`), and
the Bug rewrite pair and the Given-When-Then example (`rewrite-examples.md`). `SKILL.md` keeps a short
Spike and Discovery template with the required sections. The Vocabulary section is gone: its
definitions sit in the type sections, and the Definition of Done rule sits under Acceptance criteria.
When an upstream change touches one of the moved sections, apply it to the reference file.

### Skill distribution

Decision of 2026-12-26. Keep one editable source for shared skills and two independent
global installations. This supersedes the separate source trees described in the
2026-10-20 and 2026-12-24 intake rows. The upstream design in `4a4e3ea` would link
one global installation to the other. Separate global files keep updates, backups and
provider-specific behavior independent. Only the local Codex discovery paths in this
checkout use symlinks. See [package selection](docs/architecture.md#module-boundaries)
and [verification](README.md#update-or-verify-only-skills).

### `install.sh` — workspaces, backup rotation, stale ownership

This fork's `install.sh` differs from upstream in three ways. It does not install skill-creator
evaluation workspaces (top-level `<name>-workspace/` directories, which `.gitignore` already keeps out
of the repository), and it treats copies an earlier run installed as stale. It keeps the newest three
`<timestamp>` backups in each of `~/just-works-backups/` and its `skills-only/` subdirectory
(`--keep-backups N`, `0` keeps all). Runs in the same second reserve distinct directories.
Rotation includes the [numbered backups](README.md#update-or-verify-only-skills).
A run without `--prune` keeps ownership of the stale entries it reports, so a
later `--prune` run can still remove them. Verification warns about these entries and
requires one record per current package. When an upstream installer change is imported, keep all
three. `install.bat` and the Node CLI share the workspace exclusion. Backup rotation
and pruning are specific to `install.sh`.

## Intake log

| Date | Upstream SHA | Change | Disposition | Reason |
|---|---|---|---|---|
| 2026-09-22 | `fd8a20b`, `8ddedd7` | force one model for all subagents | **rejected** | Collapses per-role routing; verified against the running binary |
| 2026-09-22 | `6633a1c`, `ce7e828` | subagent depth/concurrency caps | **adapted — applied in `d92d6fe`** | Set depth 1 and concurrency 2 directly in this fork's settings |
| 2026-09-22 | 12 file deletions | remove Dart/Flutter/Python-architecture/sprint capabilities | **deferred** | Retirement is a separate decision; see the per-path table |
| 2026-09-22 | `2766626`, `9a4e396` | migrate rtk hook to native invocation | **deferred** | Needs a coordinated settings + installed-hook change and a behaviour comparison |
| 2026-09-22 | `3370412` | drop unrecognised settings keys; `~/`-anchored deny rules | **adapted — applied in `d92d6fe`** | Deny-rule half already present (5 `Read(~/…)` rules). Renamed the one unrecognised key here; upstream's diff touches keys this fork does not have, so the fix was re-derived rather than imported. See "Settings keys" |
| 2026-09-22 | `a31e42c` | add `synthetic-user-research` skill | **deferred** | No identified need |
| 2026-09-22 | `1836546` | change `minimal-coding` trigger | **deferred** | Behaviour change; evaluate against `/goal` routing |
| 2026-09-22 | `180677a` | statusline rewrite | **deferred** | Adopt only if it fixes an actual problem |
| 2026-09-22 | `78521a7` | remove ClickUp MCP server | **deferred** | Separate decommissioning decision |
| 2026-09-22 | `18d672d`, `6e81e71`, `523c880`, others | pruning, docs, skill removals | **deferred** | Reviewed, nothing required here |
| 2026-09-27 | `2766626`, `9a4e396` | migrate rtk hook to native invocation | **rejected** | The rtk hook is removed here instead; see "rtk hook" |

**Batch status: reviewed. Zero imported; two change groups adapted (caps and settings-key rename),
both applied in `d92d6fe`. The rtk migration was subsequently rejected on 2026-09-27.**

Second batch: the nine upstream commits from `a31e42c` (exclusive) to `060e8a9`, reviewed on
2026-10-05 against fork HEAD `aa92a5d`.

| Date | Upstream SHA | Change | Disposition | Reason |
|---|---|---|---|---|
| 2026-10-05 | `9ca8f8e` | add `predictive-ux-evaluation` skill | **imported** | Taken verbatim into both skill trees; no overlap with existing skills |
| 2026-10-05 | `eded03b` | add `human-writing` skill | **imported** | Taken verbatim into both skill trees; README line rewritten here because upstream's README differs |
| 2026-10-05 | `9876699`, `060e8a9` | plain-wording rules against AI-writing tells | **adapted** | Three-way merged into `CLAUDE.md`, `AGENTS.md`, `CLAUDE-CHAT.md` and the Compressed output style. In `CLAUDE.md` the block sits before this fork's Action safety and Editing safety paragraphs; upstream's older Destructive action safety paragraph was not taken |
| 2026-10-05 | `cb6dd87` | move ticket metadata to native tracker fields | **adapted** | Three-way merged onto this fork's `ticket-writing`, which keeps its ClickUp-derived rules (Fields vs body, Working in a tracker); `references/rewrite-examples.md` taken verbatim |
| 2026-10-05 | `8a425b3`, `1b2d059` | retarget prompting skills; rename skill folders | **adapted** (Fable only) | `fable-5-1-prompting` replaces `fable-5-prompting`; its pointer to Opus checklists now names `opus-5-5-prompting`'s migrate mode, because this fork's package of that name has no checklists |
| 2026-10-05 | `8a425b3` | upstream's `opus-5-5-prompting` | **rejected** | This fork has its own `opus-5-5-prompting` package (added 2026-10-03) |
| 2026-10-05 | `8a425b3` | upstream's `gpt-6-prompting` | **deferred** | Differs from this fork's skill of the same name (307 vs 112 lines); needs a side-by-side comparison before either replaces the other |
| 2026-10-05 | `8a425b3` | `gemini-3-prompting` retargeted to Gemini 3.x | **deferred** | This fork retired `gemini-3-prompting` on 2026-10-03 in favour of `gemini-3-8-flash-prompting`; revisit if prompts for other Gemini 3.x models are needed |
| 2026-10-05 | `88ff88e`, `1b2d059`, `611c10c` | effort override, autocompact, subagent cap values | **rejected** | Upstream tuning of its own values. This fork never had the effort override and keeps autocompact 65 and concurrency 2 (see "Operational limits"); the `CLAUDE.md` paragraph these commits edit does not exist here |

**Second batch status: reviewed. Two skills imported, three change groups adapted, the remaining
changes rejected or deferred as listed.**

Third batch: the six upstream commits from `060e8a9` (exclusive) to `fc9318c`, reviewed on
2026-10-10 against fork HEAD `b13024c`.

| Date | Upstream SHA | Change | Disposition | Reason |
|---|---|---|---|---|
| 2026-10-10 | `c4423f8` | extend `human-writing` with scope decisions and document-specific rules | **imported** | Taken verbatim into both skill trees; this fork's copies were unchanged since the 2026-10-05 import |
| 2026-10-10 | `af9c9f0` | add `staged-docs` skill | **imported** | Taken verbatim into both skill trees, including the Codex-only `agents/openai.yaml`. It runs only when invoked (`disable-model-invocation: true`), and its review page loads scripts from cdn.jsdelivr.net. README line rewritten here because upstream's README differs; skill counts in `docs/architecture.md` updated |
| 2026-10-10 | `bf22dce` | reader and repetition rules from `human-writing` | **adapted** | Three-way merged without conflicts into `CLAUDE.md`, `AGENTS.md`, `CLAUDE-CHAT.md` and the Compressed output style; the rules sit in this fork's existing plain-wording and readers blocks |
| 2026-10-10 | `ffbd918` | `"idleCompaction": false` | **adapted** | Set in this fork's `.claude/settings.json` by the maintainer, because the reliability guard blocks agent edits to that file. The key is in the settings schema of the Claude Code 2.1.294 binary ("Set to false to stop Claude Code from compacting a long conversation while the session is idle") and absent from 2.1.289. `settings.json.default` is unchanged, so global installs keep the default |
| 2026-10-10 | `fc9318c` | replace `bmad-workflows.md` with the BMAD v7 guide | **imported** | Taken verbatim; this fork's copy was unchanged since the merge base. The guide describes Dynokostya/BMAD-METHOD, not this repository's skills |
| 2026-10-10 | `12bd8b2` | rename `CLAUDE-CHAT.md` to `web-chat-prompt.md` | **rejected** | Nine files in this fork use the name, including the installer and a reliability test. The rename changes no behaviour and would leave an installed `~/.claude/CLAUDE-CHAT.md` orphaned |

**Third batch status: reviewed. Three changes imported, two adapted, one rejected.**

Fourth batch: the three upstream commits from `fc9318c` (exclusive) to `80542b0`, reviewed on
2026-10-20 against fork HEAD `9f141d9`. `80542b0` touches 142 files, so it is split into rows by
change.

| Date | Upstream SHA | Change | Disposition | Reason |
|---|---|---|---|---|
| 2026-10-20 | `47f99d4` | force subagents to Sonnet 5.5, concurrency 5, `modelSettings` effort `high` | **rejected** | Keeps `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` (see "Subagent model routing"). This fork keeps concurrency 2 and never had the effort override, and the `CLAUDE.md` paragraph the commit edits does not exist here |
| 2026-10-20 | `891f315` | Rule 2: no plain-text option menus | **rejected** | Removes a clause in upstream's Rule 2 that let long decisions skip AskUserQuestion. This fork's Rule 2 has no such clause |
| 2026-10-20 | `80542b0` | `csharp-coding`, `python-coding`, `react-coding`, `rest-api`, `shadcn-ui-coding`, `tailwind-css-coding`, `swift-coding`, `typescript-coding` | **imported** | Taken verbatim into both skill trees. Corrects the HttpClient lifetime rule (Microsoft Learn, "HttpClient guidelines for .NET"), React Compiler memoization (react.dev), Swift capture lists (The Swift Programming Language, ARC chapter), Tailwind v4 spacing and renames (Tailwind upgrade guide), shadcn Base UI `render` and Field forms (ui.shadcn.com), and Zod 4 and enum facts. Most cuts are examples. Lost rules: Python mutable default arguments, and Tailwind's ban on invented class names. `shadcn-ui-coding` now defers dark mode to `tailwind-css-coding`, so both came in together |
| 2026-10-20 | `80542b0` | `plantuml-diagramming` | **imported** | Taken verbatim as a whole directory, because SKILL.md now points to sections moved into `references/`. Its new file-placement rule repeats the `diagrammer` agent's rule without conflict |
| 2026-10-20 | `80542b0` | `human-writing`, `predictive-ux-evaluation`, `staged-docs` | **imported** | Taken verbatim into both skill trees; `staged-docs` keeps the Codex-only `agents/openai.yaml`. `human-writing` drops `references/sources.md` (an unlinked bibliography) and two minor rules. `staged-docs` asks through AskUserQuestion when the host has it and relies on the new `human-writing` |
| 2026-10-20 | `80542b0` | `fable-5-1-prompting` restructure | **adapted** | Upstream's SKILL.md and new `references/` taken. The pointer to `opus-5-5-prompting`'s migrate mode is re-applied in `references/migration.md`, where upstream moved the paragraph |
| 2026-10-20 | `80542b0` | `ticket-writing` de-duplication | **adapted** | Three-way merged. The one conflict, in Anti-patterns, is resolved with upstream's shorter list followed by this fork's five additions |
| 2026-10-20 | `80542b0` | `minimal-coding` | **rejected** | Carries the deferred `1836546` trigger change, drops the stop-control, annotation and runnable-check rules, and adds "implement the narrower interpretation", which contradicts `CLAUDE.md` Rule 2 |
| 2026-10-20 | `80542b0` | `opus-5-5-prompting`, `gpt-6-prompting`, `gemini-3-prompting`, `synthetic-user-research` | **rejected / deferred** | Dispositions unchanged from the second batch. Upstream's GPT-6 model and effort table now matches OpenAI's documentation, but this fork's package names no model IDs, so no fork fact is wrong |
| 2026-10-20 | `80542b0` | writer agents: Quality checks from project config, a Report section, `rest-api` loaded on demand, `react-code-writer` loads `typescript-coding`, Scope sections removed | **adapted** | Three-way merged into the `.claude` and `.codex` agents. This fork keeps its descriptions (without "including small fixes"), `model: inherit`, and the Codex model lines |
| 2026-10-20 | `80542b0` | `prompt-writer` loads only the target model's skill | **adapted** | The Skill tool replaces four preloaded skills; this fork's Gemini 3.8 Flash row stays. The subagent documentation (code.claude.com/docs/en/sub-agents) confirms that subagents can invoke skills through the Skill tool |
| 2026-10-20 | `80542b0` | delegation rules in `CLAUDE.md` and `AGENTS.md`; Rule 2 extension | **rejected** | This fork's `CLAUDE.md` and `AGENTS.md` follow the global versions (`b61dcbf`, `6341a2a`), whose Agents section has the main session handle small targeted work directly |
| 2026-10-20 | `80542b0` | delete `diagrammer`, `git-sync`, `project-docs`, `docs/`, `web-chat-prompt.md` | **rejected** | See "Capability deletions". `ticket-creator` and the ClickUp MCP server are already absent here |
| 2026-10-20 | `80542b0` | Compressed output style without the plain-wording block | **imported** | All three installers also install `CLAUDE.md`, which carries the same block, so sessions loaded it twice |
| 2026-10-20 | `80542b0` | installers keep destination directories when backups are off | **adapted** | `bin/cli.mjs` and `install.bat` deleted each destination directory, such as `~/.claude/skills`, before copying when backups were off. They now delete only files, as `install.sh` already did. Upstream's installer rewrite (per-entry manifest, Codex skills built from `.claude/skills`, `CLAUDE_CONFIG_DIR` and `CODEX_HOME` targets) is not taken, because `install.sh` has its own manifest and this fork keeps both skill trees. The maintainer ran `HOME=/tmp/jw-home node bin/cli.mjs --no-backup` against a temporary home with a user-owned `~/.claude/skills/my-own-skill`; the skill survived and the installer removed nothing. `install.bat` is checked by reading only, because it was not run on Windows |
| 2026-10-20 | `80542b0` | `package.json` excludes `__pycache__` | **adapted** | `npm pack --dry-run` listed two `.pyc` files from `.claude/hooks/`. npm already leaves out `.DS_Store` |
| 2026-10-20 | `80542b0` | Codex config keys and model pins | **deferred** | `sandbox_mode`, `hooks` and `[analytics]` are already in place. The Codex 0.162.0 binary contains both `max_threads` and `max_concurrent_threads_per_session`; whether `max_threads` is deprecated is not verified. The `gpt-5.6` default model is the maintainer's choice |
| 2026-10-20 | `80542b0` | `.env` read denial; statusline GNU `date` fallback | **rejected** | `Read(**/.env*)` already covers `.env`. This fork's statusline does not parse reset times |

**Fourth batch status: reviewed. Twelve skills and the output-style change imported, six change
groups adapted, the rest rejected or deferred.**

Fifth batch: the 23 upstream commits from `80542b0` (exclusive) to `214a4b5`, reviewed on 2026-12-24
against fork HEAD `29e4805`. Commits that mix several changes are split into rows.

| Date | Upstream SHA | Change | Disposition | Reason |
|---|---|---|---|---|
| 2026-12-24 | `994259d` | `csharp-coding`, `python-coding`, `swift-coding`, `typescript-coding`: rewrite or delete a test that would pass if the code returned an empty value | **imported** | Taken verbatim into both skill trees; this fork's copies were unchanged since the 2026-10-20 import |
| 2026-12-24 | `86a3dde` | `tailwind-css-coding` description limited to projects that use Tailwind CSS | **imported** | Taken verbatim into both skill trees |
| 2026-12-24 | `f49de1a` | `human-writing`: status written as a fact about the work, no agent "I", no unrequested time or place | **adapted** | `references/machine-tells.md` taken verbatim. Upstream's two paragraph changes in `SKILL.md` are applied on top of this fork's own edits (`475dac1`, `022ccd9`) |
| 2026-12-24 | `0dbae83` | drop `[features] multi_agent` from the Codex configs | **adapted** | Removed from all four baselines. `codex features list` (0.180.0) marks the flag deprecated and still reports it as `true` with the key absent from the project and user configs. The `hooks.json` format fix in the same commit is already in place here |
| 2026-12-24 | `0dbae83`, `db264df` | Codex model `gpt-6.3-astra` and its effort levels | **deferred** | The default model is the maintainer's choice, as in the fourth batch |
| 2026-12-24 | `56b339a`, `f0a0fc0`, `944d377`, `f49de1a` | rewrite the Compressed output style: whole sentences, a report order, fenced paste-ready text, embedded visuals, no "I" | **imported** | Approved by the maintainer; `compressed.md` taken verbatim. Anthropic's Opus 5.6 prompting guide ("Make writing easier to follow") advises removing rules that drop grammar for brevity if the writing is hard to follow, and the earlier style had such rules. The file also brings `keep-coding-instructions: true`, which keeps Claude Code's built-in software engineering instructions under this style when the full system prompt is in use (code.claude.com/docs/en/output-styles). The compressed-style sections of `AGENTS.md` and `CLAUDE-CHAT.md` are unchanged |
| 2026-12-24 | `f49de1a`, `56b339a` | `CLAUDE.md`: write about the work and not the writer, checks that can fail and finish, promised items handed over, limits of a result near the top | **adapted** | Approved by the maintainer together with the output style and added to this fork's Rules 3 to 5 and Core Behavior. First person also stays in messages drafted in the user's voice, because this fork has a Colleague messages section |
| 2026-12-24 | `f49de1a`, `f0a0fc0`, `944d377` | the same wording, fenced-text and visuals rules in `AGENTS.md` | **deferred** | The approval covered Claude's instructions only |
| 2026-12-24 | `557eabb` | `opus-5-6-prompting` replaces upstream's `opus-5-5-prompting` | **adapted** | Taken into both skill trees without the pointer to `fable-5-2-prompting`, which does not exist here. By the maintainer's decision it replaces this fork's own `opus-5-5-prompting`; `prompt-writer`, the README and `docs/architecture.md` name the new skill |
| 2026-12-24 | `9a17158`, `326ae8a`, `56b339a` | `design` skill, which absorbs and deletes `predictive-ux-evaluation` | **adapted** | Taken into both skill trees with a stated boundary to `hallmark` (see "`design` and `hallmark`"). The seven evaluation reference files are byte-identical to this fork's, and `evaluate.md` is the former `SKILL.md` without its frontmatter |
| 2026-12-24 | `8d56d8f` | `business-documentation` skill | **deferred** | No identified need. It installs Playwright, Chromium and docx-js, and needs LibreOffice |
| 2026-12-24 | `86a3dde` | `skill-guard.sh`, a hook that blocks the first write to a code file until the coding skills are loaded | **deferred** | Enforces what `CLAUDE.md` already asks for. It adds a second blocking `PreToolUse` hook beside the reliability gate and needs a change to `.claude/settings.json`, which agents cannot edit |
| 2026-12-24 | `3977af2` | `AGENTS-CHAT.md` for chat assistants | **deferred** | Serves the same purpose as this fork's `CLAUDE-CHAT.md` with different rules; needs a side-by-side comparison |
| 2026-12-24 | `86a3dde`, `a88e256`, `808c198` | delegation rules, writer-agent descriptions, prompting-skill descriptions, `AGENTS.md` Rule 4 | **rejected** | This fork's Agents section already keeps code edits in the main session, and its writer descriptions already limit those agents to delegated workstreams. The parallel-agents paragraph does not exist here. `AGENTS.md` follows the global version |
| 2026-12-24 | `86a3dde`, `808c198`, `78fd27f`, `25bf5e0`, `a1b2810`, `db264df`, `557eabb`, `214a4b5` | Claude models, effort levels, subagent cap 3, forced subagent model, removed settings keys | **rejected** | Upstream tuning of its own values, still with `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` (see "Subagent model routing"). This fork keeps concurrency 5 (see "Operational limits") |
| 2026-12-24 | `c696ca5` | `fable-5-2-prompting` | **rejected** | The Fable prompting skill was removed by the maintainer on 2026-11-22 (see "Capability deletions") |
| 2026-12-24 | `ce91624` | delete `install.bat`, `.mcp.json.default` and `.codex/hooks.json.default`; stop installing the chat prompt | **rejected** | See "Capability deletions". `CLAUDE-CHAT.md` still exists here and is installed |
| 2026-12-24 | `4a4e3ea` | install skills once to `~/.agents/skills` and symlink them into `~/.claude/skills` | **rejected** | This fork keeps two skill trees whose contents differ, and `install.sh` has its own manifest (see "`install.sh`") |
| 2026-12-24 | `75876b0` | README corrections | **rejected** | They describe upstream's repository; this fork's README is written separately |

**Fifth batch status: reviewed. Five skills and the output style imported, five change groups adapted,
the rest rejected or deferred.**

The sixth batch covers [14 upstream commits](https://github.com/Dynokostya/just-works/compare/214a4b5...0395441)
from `214a4b5` (exclusive) to `0395441`, reviewed on 2026-12-28 against fork HEAD `15ac097`.
The merge `6a40fa6` has the same tree as `5299cb2`. The rows below group related changes and
split commits where the decisions differ.

| Date | Upstream SHA | Change | Disposition | Reason |
|---|---|---|---|---|
| 2026-12-28 | `208a3f2` | `staged-docs` review page dependencies and integrity hashes | **imported** | The previous Mermaid release was affected by [GHSA-7rqq-prvp-x9jh](https://github.com/advisories/GHSA-7rqq-prvp-x9jh). All three hashes match the pinned CDN files. |
| 2026-12-28 | `64d1b08` | Claude Code project and install rules for secret files | **adapted** | Both profiles cover package, cloud, GitHub CLI and Codex credentials and Terraform variables in `.tfvars` and `.tfvars.json` files. Both restrict `.env*` edits except for `.env.example`. Only the project denies reads of `.sqlite` and `.db` files. |
| 2026-12-28 | `54254b1` | Azure key filter in both Codex Azure templates | **imported** | The provider needs the key. Commands launched by Codex do not need to inherit it. |
| 2026-12-28 | `9f7852c`, `f8b41ef` | Python, C#, Swift and TypeScript test guidance | **adapted** | Supersedes the rule from `994259d`. An empty result can be correct, and tests can check side effects. Strengthen tests that miss the intended regression within the task's scope. Report unrelated gaps. |
| 2026-12-28 | `9f7852c` | Shorter [minimal-coding](.claude/skills/minimal-coding/SKILL.md) and [license](.claude/skills/minimal-coding/LICENSE) | **adapted** | Keep local activation and opt-out rules, runnable regression checks and the MIT notice for DietrichGebert's ponytail. Narrow the agreed scope only with user approval. |
| 2026-12-28 | `9f7852c` | Shorter [python-coding](.claude/skills/python-coding/SKILL.md) | **adapted** | Keep exception chaining, resource ownership and tests for valid `None` results and side effects. Use the project's HTTP package consistently. Mark which Python versions support the syntax and task cancellation. |
| 2026-12-28 | `f8b41ef` | TypeScript, React, Tailwind CSS and shadcn/ui | **adapted** | Match compiler defaults and module imports to the runtime. Check the installed React, Zod, Tailwind and TanStack Table versions before choosing APIs. |
| 2026-12-28 | `f8b41ef` | Swift concurrency, REST requests and PlantUML styling | **adapted** | Account for target isolation settings and platform availability. Distinguish idempotent retries from conflicts and check the webhook sender's retry policy. Keep activity colors in styles and specify gradient directions. |
| 2026-12-28 | `f8b41ef` | C# target versions and blocking on tasks | **rejected** | The fork already checks targets through C# 15. Its [async guidance](.claude/skills/csharp-coding/SKILL.md) explains why wrapping a blocking wait in `Task.Run` can still starve the thread pool. |
| 2026-12-28 | `208a3f2` | Design timing estimates and verification with `KLM-web-2` | **adapted** | Count mouse movement and button presses separately. When comparing an old report, add 0.20 s only for clicks folded into movement. Leave explicit clicks, hovers and taps unchanged. |
| 2026-12-28 | `9f7852c` | Changes that require readers to act | **adapted** | Keep the action and affected group even when few readers need it. Retain the local distinction between planned and running checks. |
| 2026-12-28 | `0395441` | Review findings and resuming older work in both clients | **adapted** | Check findings and old plans against the current requirements and code. Honor the agreed review limit without imposing a three-round cap. |
| 2026-12-28 | `c779ad4` | [staged-docs tests](tests/skills/test_staged_docs.py) | **adapted** | Exercise the checkout's proposal script and actual review template with temporary documents and a loopback server. The source runner discovers the tests without a model evaluation. |
| 2026-12-28 | `64d1b08` | [Claude Code permission tests](tests/reliability/README.md#claude-code-permissions) | **adapted** | Check both profiles with synthetic paths. Keep the installed CLI check optional and limit it to file operations against a local mock API. |
| 2026-12-28 | `c779ad4` | [Instruction and skill comparisons](evals/behavior/README.md) | **adapted** | Prepare tasks and score saved observations offline. Check actual file contents and separate automatic skill selection from comparisons that supply the skill text. Keep client setups separate and pair matching cases and repetitions. |
| 2026-12-28 | `c779ad4` | Upstream client runners, model judges and published results | **deferred** | Live comparisons need an approved budget and evidence from this fork's own profiles. The [calibration tests](tests/skills/test_behavior_evals.py) use synthetic data. |
| 2026-12-28 | `c779ad4` | Execute model-generated SQL in the evaluator | **rejected** | Responses are untrusted input. The offline scorer treats them as data. |
| 2026-12-28 | `bbbb1e4`, `3ddef0a` | [Shared prompting guidance](.claude/skills/prompting/SKILL.md) and [Jinja examples](.claude/skills/prompting/references/jinja-patterns.md) | **adapted** | Keep both `prompt-writer` agents and choose Opus 5.6 and Claude Science guidance by the prompt's target. Read applicable instructions and consult vendor guides for model-dependent advice. Preserve required safeguards before a failure occurs. Render Jinja examples and check JSON keys after serialization. |
| 2026-12-28 | `208a3f2` | [Ticket workflow](.claude/skills/ticket-writing/SKILL.md) and [examples](.claude/skills/ticket-writing/references/rewrite-examples.md) | **adapted** | Choose the ticket type first. Keep tracker discovery, duplicate checks, native fields and the fork's separate references. Match the CSV row limit in both acceptance formats. |
| 2026-12-28 | `208a3f2`, `75e706d`, `c779ad4` | [Staged drafting and review](.claude/skills/staged-docs/SKILL.md) | **adapted** | Group short sources while accounting for each one. Keep all key claims and their sources. Follow the fork's rule on confirmed roles during setup, drafting and review. Keep manual invocation and local delegation limits. |
| 2026-12-28 | `208a3f2` | [Review server](.claude/skills/staged-docs/references/proposals.md#serving-a-remote-review) | **adapted** | Require Python 3.10 or later. Keep loopback as the default. Accept the bound address and explicitly allowed browser addresses, with a matching host and port for browser submissions. |
| 2026-12-28 | `c779ad4` | File preservation in [local evaluation cases](evals/behavior/cases.json) | **adapted** | Judge whether a failed write preserves the original. A private temporary subdirectory on the same filesystem is valid. Score cleanup separately. |
| 2026-12-28 | `c6430a1`, `c779ad4` | [CI](.github/workflows/ci.yml) and installer checks | **adapted** | Run ShellCheck, Node.js syntax checks and the fork's [source suites](tests/run_checks.py) with Jinja2. The suites exercise both installers and local skill policies without an installed client or live model. |
| 2026-12-28 | `64d1b08` | `skill-guard` and its tests | **rejected** | Retrying a blocked edit can succeed without loading the skill. Keep the existing routing checks and reliability hooks. The fork already removed the `rtk` rewrite hook. |
| 2026-12-28 | `64d1b08`, `75e706d` | Claude model, effort, concurrency and timeout settings | **rejected** | Keep model selection by role, explicit parallelism limits and the existing timeouts. Upstream's personal profile describes a different workload. |
| 2026-12-28 | `64d1b08` | Claude settings metadata and alternate configuration directories | **deferred** | Custom paths need consistent support in the installers, hooks and status line. Keep the current profiles outside the credential changes above. |
| 2026-12-28 | `54254b1` | Delete the Codex hook file, hooks setting and depth limit | **rejected** | Keep the notification hook and the fork's explicit configuration for both Codex profiles. |
| 2026-12-28 | `3ddef0a`, `bbbb1e4`, `0395441` | Move instruction files, replace local approval rules and remove writer agents and specialist prompts | **rejected** | Keep the root guides, `CLAUDE-CHAT.md`, explicit task permissions and writer agents for independent assignments. Keep target-specific guidance alongside `prompting`. |
| 2026-12-28 | `c6430a1` | Replace the installers and automatically retire packages | **rejected** | The retirement list includes the chat guide, `diagrammer`, `git-sync`, `project-docs` and `opus-5-6-prompting`. Keep separate client installations and manifest-scoped pruning. |
| 2026-12-28 | `c6430a1` | Preserve edited configuration, remember flags and change copy and prune behavior | **deferred** | These changes need a migration plan for this fork's manifest, backup rotation and restrictions on personal settings. |
| 2026-12-28 | `208a3f2`, `75e706d` | Design routing, component libraries and motion recipes beyond the timing fixes | **deferred** | Preserve the boundary with `hallmark`. Check the version-specific examples in a matching frontend project before adopting them. |
| 2026-12-28 | `208a3f2`, `75e706d` | `business-documentation` and `synthetic-user-research` updates | **deferred** | Both skills remain outside this fork. The changes depend on their packages and workflows. |
| 2026-12-28 | `d799af5` | BMAD v7.3.0 workflow guide | **deferred** | Projects choose their own BMAD version. The global setup does not install BMAD. The [existing guide](bmad-workflows.md) still describes the v7 draft. |
| 2026-12-28 | `5299cb2`, `6a40fa6`, `c6430a1`, `75e706d`, `0395441` | Upstream release notes, README, bootstrap example and package version | **rejected** | The 1.2.0 release describes upstream's package, installation paths and defaults. This fork documents its own setup and checks. |

**Sixth batch status: reviewed through `0395441`.** The next comparison starts after this commit.

## Vendored third-party skills

Refresh the package in `.claude/skills/` once. Compare it with the upstream source,
reapply any local edits listed below, check for a provider override and repeat the
listed verification.

| Skills | Source | Revision | License | Added in | Verified |
|---|---|---|---|---|---|
| `ai-stage-gate` | `ML-SystemDesign/MLSystemDesign` | `main`, SHA not recorded | MIT | `83d0f66` | — |
| `lossless-doc-compress` | `ML-SystemDesign/MLSystemDesign` | `main`, SHA not recorded | MIT | `8acf4c7` | — |
| `ml-system-design-review` | `ML-SystemDesign/MLSystemDesign` | `main`, SHA not recorded | MIT | `86b3e63` | — |
| `scenario-blender-*` (13: router + 12 specialists) | `scenario-labs/skills`, `skills/dcc/blender/` (family `README.md` not copied) | `9624e295fa33` | MIT | 2026-09-26 | see below |
| `ex-ussr-kinship-research` | `DenisSergeevitch/ex-ussr-kinship-research`, repository root (`README.md`, `docs/cover.jpg` and `.gitignore` not copied; `LICENSE` copied) | `5a430a2e8eb1` | MIT | 2026-10-25 | see below |
| `saas-product-demo-production`, `screen-demo-production`, `editing-montage`, `captions-media-accessibility`, `media-qc-delivery`, `media-provenance-rights`, `storyboard-previsualization`, `generated-media-qa` | `calesthio/generative-media-skills`, `skills/production/` (`EVAL.md` and `tests/` not copied, as upstream's `tools/package_skill.py` also excludes them; root `LICENSE` copied into each skill) | `8c85352d5d75` | MIT | 2026-11-04 | see below |
| `short-form-video`, `caption-animation` | `iart-ai/tiktok-video-skills`, `skills/` (per-skill `README.md` not copied; root `scripts/` and `LICENSE` copied into each skill, because both `SKILL.md` files call those scripts) | `2a775336b5a6` | MIT | 2026-11-04 | see below |
| `app-demo-agent`, `voice-generation`, `music-generation`, `media-utils` | `michaelboeding/skills`, `skills/` (`device-framer` not copied; root `LICENSE` copied into each skill) | `9e7cf764f36c` | MIT | 2026-11-04 | see below; local edits |
| `demo-video` | `Hmache/demo`, repository root (`README.md` not copied) | `c78aa32fbcf3` | MIT | 2026-11-04 | see below; local edits |
| `c4-architecture` | `lmammino/c4-codebase-architecture-skill`, `skills/c4-codebase-architecture/SKILL.md` (adapted, not copied verbatim; `LICENSE` copied) | `41b9e00f33d7` | MIT | 2026-11-07 | see below; adapted |

**Blender family, verified 2026-09-26 on Blender 5.2.0 LTS** (upstream tested 5.2.1), headless with
`--factory-startup` via `--python-expr`: all 15 `bx_*.py` modules import; `bx_audit.audit` and
`bx_review.review` run on the default cube and the review sheet renders all rows and views; every skill
name the scripts reference (`scenario-blender-expert`, `scenario-blender-sculpting`) exists here.
Not verified: GUI-only paths (`bx_gui` strokes over a live bridge) and the per-domain workflows.

**Accepted (2026-09-26, owner) — reliability gate does not cover `blender -P`.** The policy layer's
script check runs for `source`, shells, `INTERPRETERS`, and command heads that look like scripts
(`classify_segment` in `plugins/reliability/hooks/policy.py`); `blender` matches none, and no rule in the plugin names
it, so `blender -b --python <any file>` in this repo runs without an allowlist check — the
Write-then-run path the allowlist closes for `python3`. Left as is because:

1. The allowlist is repository policy and only this repo carries one; elsewhere `python3 x.py` is
   unchecked too, so `blender -P` opens nothing new where Blender work actually happens.
2. The interpreter list is already incomplete: `/usr/bin/swift`, `/usr/bin/tclsh` and
   `/usr/bin/jshell` are installed and absent from `INTERPRETERS` (`rules.py`). One more entry
   would imply a completeness the list does not have.
3. A bare `blender` entry misparses its flags: in the skills' own `--python-exit-code 1` invocation
   the gate would take `1` as the script path and deny with a misleading reason.

Revisit as one gate review covering every uncovered interpreter, with Blender-aware argument parsing
and tests, not as a one-off entry.

**Genealogy skill, verified 2026-10-25.** `verify_tree_equivalence.py` reports both copies equivalent
to the upstream checkout with the three uncopied names excluded, and to each other. The frontmatter
`description` is 880 characters (1329 bytes in UTF-8), under the 1024-character limit that Codex
counts with `chars().count()` (`openai/codex`, `codex-rs/ext/skills/src/loader/metadata.rs`). The three
scripts use the standard library only, make no network or subprocess calls, and `init_case.py` writes
only inside `--case-dir`. The maintainer ran them from the `.claude/` copy outside Claude, with the
conda base `python3` (version not recorded): `init_case.py` created a case in `/tmp` with all seven
files, `hash_artifact.py` hashed `LICENSE`, and `audit_evidence.py` reported no errors or warnings on
the empty registers. Not verified: the audit on filled registers, and the research workflow itself.
In this repository the reliability policy denies the scripts to agents until the owner pins them in
`.claude/allowed-scripts.json`; repositories without an allowlist run them unchecked.

**Demo-video skills, verified 2026-11-04.** `verify_tree_equivalence.py` reports all 15 skills
equivalent to their upstream checkouts with the exclusions in the table, and the `.claude/` and
`.codex/` copies equivalent to each other. Every `SKILL.md` frontmatter parses as YAML, every `name`
matches its directory, descriptions run from 213 to 679 characters, and every Python file parses.
Codex 0.164.0 lists them through `codex app-server` (`skills/list`) with no errors, from
`~/.agents/skills` in another repository and also from `.codex/skills` in this one. Not
verified: no bundled script was run and no workflow was exercised, because the reliability policy
denies these scripts to agents until the owner pins them in `.claude/allowed-scripts.json`.

Local edits:

- The `SKILL.md` files of `app-demo-agent`, `voice-generation` and `music-generation` replace
  `${CLAUDE_PLUGIN_ROOT}/skills` with `${CLAUDE_SKILL_DIR}/..`. Claude Code substitutes
  `${CLAUDE_PLUGIN_ROOT}` only in plugin skills and `${CLAUDE_SKILL_DIR}` in all skills
  (code.claude.com/docs/en/skills, "Available string substitutions"). In a loaded skill, Claude Code
  rendered `~/.claude/skills/voice-generation/../voice-generation/scripts/gemini_tts.py`. Of the 33
  script references in these files, 31 resolve to files and the other two name the absent
  `device-framer`. Codex's skills documentation mentions no variable substitution, so in Codex the
  agent has to resolve these paths from the skill's location; this is not tested.
- `demo-video`, `app-demo-agent`, `voice-generation` and `music-generation` are manual-only, because
  they spend money on paid APIs or drive a live site. Each `SKILL.md` adds
  `disable-model-invocation: true`, and each skill adds `agents/openai.yaml` with
  `allow_implicit_invocation: false`, as `github-presentation` does. A fresh Claude Code session started
  in another repository refused the Skill tool call for `demo-video` with "cannot be used with Skill
  tool due to disable-model-invocation", and did not list the four. A session that was already open
  when the frontmatter changed still loaded the skill. Codex's refusal of implicit invocation is not
  tested.

`demo-video` keeps placeholders in the parsed scenario and marks text inputs that use environment variables. The recorder expands only marked `type` and `fill` inputs and withholds failure details and screenshots after use. Existing JSON text stays literal. Refresh `scenario.py`, `record.js` and `input-text.cjs` together in the cache.

Known limits of these copies:

- `device-framer` is left out because its frames take 18 MB, so the device-frame step of
  `app-demo-agent` fails. Answer "No" to that step.
- `voice-generation` and `music-generation` send text to Google, OpenAI, ElevenLabs, Suno or Udio and
  need the matching paid API key. Their scripts load keys from `~/.config/skills/.env`, `~/.env`, or a
  `.env` up to ten directories above the script. The Google scripts need the `google-genai` package.
- `demo-video` runs its `setup.sh`, which installs Playwright with `npm install -g`, installs Python
  packages with `pip --break-system-packages` when it can, and downloads models and fonts. It drives
  the target site in a real browser, so an application's paid calls run during recording. Its
  `SKILL.md` also names `device_bash`, a tool neither Claude Code nor this repository provides.
- `captions-media-accessibility` shows commands with upstream's repository path; the validator is at
  `scripts/validate_captions.py` inside the skill. `generated-media-qa` names
  `precise-video-description` and `video-description-oversight`, which exist upstream and are not
  copied here.
- The render commands in `short-form-video` and `caption-animation` use Remotion, which has its own
  license (see below).

**`c4-architecture`, adapted 2026-11-07.** This skill is not a verbatim copy, so a refresh is a manual
merge rather than a `diff -r` and copy. Taken from upstream's single `SKILL.md`: the principles, the
six-phase repository workflow, the questions, the heuristics by codebase shape, the treatment of
infrastructure, the output template, and the quality bar, now in `references/reverse-engineering.md`.
Changed here:

- Diagrams are C4-PlantUML from PlantUML's bundled standard library (`!include <C4/...>`) instead of
  upstream's default of Markdown plus Mermaid.
- Every element carries a status (Observed or Inferred when reverse engineering, Given or Proposed when
  designing), shown in the diagram with a dashed tag and listed with its evidence in the text.
- The greenfield mode (`references/greenfield.md`), the syntax reference (`references/c4-plantuml.md`),
  and the local verification steps in `SKILL.md` are written here. The "Library or SDK" heuristic also
  covers plugins.
- Sequence, state, and deployment diagrams stay with `plantuml-diagramming`; the `diagrammer` agent
  loads both skills.
- The statement written before drawing and the check of both source and rendered output follow
  `magnus919/agent-skills` `c4-diagramming` (`f6dc2cea9f1e`, MIT). They are rewritten and no text is
  copied, so that license is not copied. `LICENSE` is upstream's, unchanged.

Verified 2026-11-07 with PlantUML 1.2026.9 and Graphviz 16.1.0 from Homebrew. The three examples in
`references/c4-plantuml.md`, and a diagram that uses every macro in its table, pass `-checkonly` and
render under `PLANTUML_SECURITY_PROFILE=SANDBOX`. Under that profile a `!include` of the C4-PlantUML
GitHub URL fails with exit 200; a local relative include also fails unless
`PLANTUML_SECURITY_PROFILE=ALLOWLIST` and `PLANTUML_ALLOWLIST_PATH` name its directory. The documented
SVG name check found every element name in a rendered example and rejected a name that is not in it.
Without `--disable-metadata`, PlantUML embedded the full source in the SVG (`<?plantuml-src ...?>`) and
in a PNG text chunk; with the flag, neither file contained it.
Two agent runs with the skill, reverse engineering `plugins/product-analyst` and designing a knowledge
assistant from a brief, produced context and container diagrams that pass the syntax check and render
locally, with an element status table; three claims of the reverse-engineered diagram were checked
against the plugin's files. Runs of the `diagrammer` agent at `6bb506d` on the same two requests drew
plain `rectangle` elements without the C4 library, a legend, or element status. `evals/evals.json` holds
these two requests and a negative case with their expectations. Not verified: Codex loading the skill,
because the reliability policy denies agents the Codex binary outside the project, and rendering inside
Codex's `workspace-write` sandbox.

**`ml-system-design` GenAI template, 2026-11-07.** `references/genai-template.md` is written here. Its
section structure comes from `ML-SystemDesign/MLSystemDesign` (MIT); RAG preparation, retrieval, and
evaluation guidance from Microsoft Azure Architecture Center, `MicrosoftDocs/architecture-center`
`docs/ai-ml/guide/rag/` at `aa230846fd13` (CC BY 4.0; the file's source line gives the attribution and
states the changes); and agent and observability requirements from `ml-system-design-review`'s
`references/modern-ai-systems.md`. No text is copied. `references/example-rag-system.md` keeps the facts
of the earlier distillation of the source's MagicSharepoint design document, rearranged into the GenAI
sections, with notes where the source does not cover a template item. `evals/evals.json` holds the five
design scenarios used to check the change (forecasting, permission-aware RAG, a tool-using agent at
production and at POC maturity, and a hybrid LLM classifier) and a routing case, with their expectations.

### Not vendored — `remotion-best-practices`

`remotion-dev/skills` (`c7cb2fdcacd1`) has no license file, and the GitHub API reports `license: null`
for it. Its `package.json` points to `remotion-dev/remotion`, `packages/skills`; that repository's
`LICENSE.md` is the Remotion License, which grants use and modification but no redistribution, and
requires a company license for for-profit organizations above three employees. Whether that license
covers the skills is not verified. This repository is public under Apache-2.0, so the skill is not
copied here. It was copied unchanged to `~/.claude/skills/` and `~/.agents/skills/` on the
maintainer's machine, where `install.sh` leaves it in place because this repository ships no entry
of that name.

### Removed 2026-11-07 — `doc-coauthoring`

Commit `db352be` copied `doc-coauthoring` from `anthropics/skills` (`skills/doc-coauthoring/SKILL.md`,
last changed upstream in `00756142ab04`) into `.claude/skills/` without a row in the table above. That
upstream directory holds only `SKILL.md`, and the GitHub API reports `license: null` for the
repository, so redistribution under this repository's Apache-2.0 license is not established. The skill
was removed. `ml-system-design` now sends generic documents to `human-writing`. `mcp-builder` and
`skill-creator`, copied in the same commit, carried their own `LICENSE.txt` and stayed until the
maintainer removed them on 2026-12-25. Copies placed by an
earlier `install.sh` run stay in place: the installer reports them as stale and deletes them only with
`--prune`. The copy remains in git history from `db352be`.

### Removed 2026-09-27 — ResumeSkills-derived Codex career skills

Commit `895d25e` copied eight skills from `Paramchoudhary/ResumeSkills` (`skills/<name>/SKILL.md`,
upstream `main`, now at `74ae19e7c62b`) into `.codex/skills/` without a row in the table above:
`application-form-filler`, `interview-prep-generator`, `job-description-analyzer`,
`linkedin-profile-optimizer`, `resume-bullet-writer`, `resume-formatter`, `resume-tailor`,
`resume-version-manager`. Two were verbatim; the rest carried partial safety edits, and several still
held worked examples that invented metrics, customers and awards, or upgraded "assisted" to "led".
They were removed together with the locally written `career-facts-guardrail`, whose rules moved into
`career-application-builder`. Replacements are written here, not vendored: `job-triage`,
`interview-drill`, and the `cv-claim-verifier` agent.

The copies remain in git history between `895d25e` and their removal. Upstream notice, for that
history:

```text
MIT License

Copyright (c) 2026 Resume Skills

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
