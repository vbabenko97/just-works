# just-works

Drop-in AI agent workflows, coding skills, and prompt standards for **Claude Code** and **OpenAI Codex**.

Fork of [dynokostya/just-works](https://github.com/dynokostya/just-works), maintained independently; upstream changes are reviewed and recorded in [UPSTREAM.md](UPSTREAM.md).

`install.sh` installs the shared skills and each client's own files. The [plugin manager](#plugins) installs plugins separately.

```mermaid
flowchart LR
  subgraph repo["This repository"]
    claude[".claude/: agents,<br>commands, output-styles, rules"]
    claudemd["CLAUDE.md, CLAUDE-CHAT.md"]
    codex[".codex/: agents, prompts"]
    agentsmd["AGENTS.md"]
    skills[".claude/skills/"]
    overrides[".codex/skill-overrides/"]
    plugins["plugins/: reliability,<br>product-analyst"]
  end
  claude -->|install.sh| home_claude["~/.claude/"]
  claudemd -->|install.sh| home_claude
  codex -->|install.sh| home_codex["~/.codex/"]
  agentsmd -->|install.sh| home_codex
  skills -->|install.sh| home_claude
  skills -->|install.sh| home_agents["~/.agents/skills/"]
  overrides -->|replace matching packages| home_agents
  plugins -->|claude plugin install| cache["Claude Code plugin cache"]
```

## Quick start

```bash
git clone https://github.com/vbabenko97/just-works.git
cd just-works
./install.sh
```

The installer overwrites the global `~/.claude/CLAUDE.md`, `~/.claude/CLAUDE-CHAT.md` and `~/.codex/AGENTS.md`, and asks first whether to back up the existing destinations. Read [Installation](#installation) for what it keeps, what it replaces, and its options.

Install globally to use shared agents, coding skills, and documentation workflows across projects. Keep project skill directories for skills specific to that project.

Use the global installer for Codex setup. This repo's `.codex/config.toml` also loads as a project layer when Codex trusts this checkout; see [Codex ownership](UPSTREAM.md#codex-ownership--installation-baseline-and-a-live-project-layer).

## What's Inside

**Concise responses** — `minimal-coding` guides least-code solutions. This repo's `.claude/settings.json` selects the `compressed` output style, which trims filler, hedging, and emojis to reduce response tokens and context use, potentially lowering token-based costs. The global installer uses `settings.json.default`, which selects `default` (and keeps an existing config unless `--replace-config` is passed).

**Full Claude Code fluency** — uses the whole toolset by default: `AskUserQuestion` for structured choices, rich markdown, `TaskCreate` progress tracking, and parallel tool calls.

**Context-isolating subagents** — delegates independent workstreams, such as one of several parallel changes, to subagents that carry their own context; the main session makes other code edits itself with the matching coding skill.

**Agents** — language writers for delegated workstreams (`python`, `typescript`, `swift`, `csharp`, `react`, `flutter`), plus `prompt-writer`, `diagrammer`, `reviewer`, `test-runner`, `docs-agent`, `refactor-agent`, `cv-claim-verifier`, and a personal-finance set (`personal-cfo-agent`, `risk-officer-agent`, `investment-committee-agent`, `career-capital-agent`). 17 per provider, plus three Claude-only `/goal` roles (`goal-architect`, `goal-implementer`, `goal-security`).

**Commands** — `project-docs` and `git-sync` (Claude & Codex), `plan-reviewer` (Codex).

**Skills** — describe the task in your own words. [Claude Code](CLAUDE.md#skills) and [Codex](AGENTS.md#skills) use the requested outcome to choose skills at each step. For example, asking for a RAG design points to `ml-system-design`. Asking for a review of an existing design points to `ml-system-design-review`. Translating either request calls for neither skill.

The model can miss a match. To select a skill yourself, use `/skill-name` in Claude Code or `$skill-name` in Codex. Invoke `goal`, `independent-review-loop` and `staged-docs` explicitly. [Check what actually loaded](docs/architecture.md#skill-selection).

| Area | Skills |
|---|---|
| Coding standards | Python, TypeScript, React, Tailwind, shadcn/ui, Swift, C#, Dart/Flutter |
| REST APIs | `rest-api` URL conventions, methods, status codes, errors, pagination, versioning and authentication |
| Repository cleanup | `repo-professionalizer` reorganizing a repository for review, handoff or open source |
| Architecture patterns | DDD, feature-driven |
| Lifecycles and state machines | `state-modeling` when a lifecycle needs an explicit state machine, the state table, one transition function, exhaustiveness checks and conditional writes, with patterns for Python, C# and TypeScript and an audit procedure for implicit state machines |
| Issue-tracker tickets | `ticket-writing` titles, sections per ticket type, acceptance criteria and bug reproduction fields for Jira, Linear, ClickUp, GitHub Issues and Asana<br>`sprint-estimation` story points, when asked for an estimate |
| SQL | `sql-assistant` writes, reviews, optimizes, and converts SQL for PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, SQLite, BigQuery, Snowflake, and DuckDB, with per-engine references and rules for when SQL may be executed |
| ML system design | `ml-system-design` for predictive ML, RAG, LLM applications and agents<br>`ml-system-design-review` for design documents or repository evidence. Unresolved critical findings veto approval, regardless of the average grade.<br>`ai-stage-gate` for Go/Kill reviews |
| C4 architecture diagrams | `c4-architecture` draws system context, container and component views in C4-PlantUML, from an existing repository or from requirements, and renders them locally; the `diagrammer` agent loads it |
| PlantUML diagrams | `plantuml-diagramming` diagram type selection, syntax and styling for `.puml` files |
| Data analysis | `ai-analyst-pipeline` six-phase analysis of CSV or Excel data, from framing the question to validated findings, charts and delivery |
| ML experiment discipline | `ml-problem-and-data-audit` problem contract, data, split, and leakage audit with a readiness verdict<br>`ml-experiment-protocol` baselines, fair comparison, and protected final test<br>`ml-provenance-and-handoff` run records and reproducible result notes<br>`scikit-learn` implementation patterns that follow the accepted protocol |
| Document work | `lossless-doc-compress` compression with preservation checks<br>`human-writing` for documents that readers outside the project can follow<br>`staged-docs` for building a document with its author piece by piece, invoke manually with `/staged-docs <topic>` |
| Web interface design | `design` prototypes of one UI piece behind a picker, predictive usability evaluation, motion, typography and hierarchy, fixes for a generic look, and mobile feel |
| Prompts and agent instructions | [`prompting`](.claude/skills/prompting/SKILL.md) writes and reviews prompts for any model, including shared instructions and [Jinja templates](.claude/skills/prompting/references/jinja-patterns.md). It uses `opus-5-6-prompting` for Opus 5.6 and `claude-science-prompting` for Claude Science when enabled. [Manual-only skills](docs/architecture.md#skill-selection) require explicit invocation. |
| Blender 5.2 expert tools | `scenario-blender-expert` router + 12 specialists, from scenario-labs/skills |
| Evidence-first family-history research in former-USSR and Russian Empire archives | `ex-ussr-kinship-research`, from DenisSergeevitch/ex-ussr-kinship-research |
| Demo-video production | `saas-product-demo-production`, `screen-demo-production`, `storyboard-previsualization`, `editing-montage`, `captions-media-accessibility`, `generated-media-qa`, `media-provenance-rights`, `media-qc-delivery`, from calesthio/generative-media-skills<br>`short-form-video`, `caption-animation`, from iart-ai/tiktok-video-skills<br>`app-demo-agent` with `voice-generation`, `music-generation`, `media-utils`, from michaelboeding/skills<br>`demo-video`, from Hmache/demo<br>`app-demo-agent`, `voice-generation`, `music-generation` and `demo-video` invoke manually, because they call paid APIs or drive a live site |
| Job applications | `career-application-builder` evidence-checked CVs and letters<br>`job-triage` vacancy screening<br>`interview-drill` mock interviews |
| MSCA Postdoctoral Fellowship 2026 applications | Invoke `msca-pf-european-2026` for drafting and final checks or `msca-pf-2026-reviewer` for independent review. Both use the [2026 rules](.claude/skills/msca-pf-european-2026/references/official-rules-2026.md). Keep proposal materials and voice profiles outside the skill trees. |
| Personal finance | `bank-broker-due-diligence`, [`cashflow-and-net-worth-auditor`](.claude/skills/cashflow-and-net-worth-auditor/references/data_contract.md#unresolved-numeric-inputs), `debt-and-obligation-prioritizer`, `emergency-fund-planner`, `finance-data-normalizer`, [`finance-privacy-redactor`](.claude/skills/finance-privacy-redactor/SKILL.md) (local redaction guide), `financial-stress-tester`, `income-optimizer`, `investment-policy-builder`, `portfolio-rebalancer-and-risk-review`, `subscription-and-expense-auditor`, `tax-and-residency-watch` |
| GitHub profile and README presentation | `github-presentation`, invoke manually |
| Delegated task execution | [`/goal`](.claude/skills/goal/README.md) coordinates Claude specialists and an optional Codex review. [`$goal`](.codex/skill-overrides/goal/README.md) uses the roles available in the active Codex session. |
| Independent review | [`independent-review-loop`](.claude/skills/independent-review-loop/SKILL.md) runs bounded review and fix rounds. A second recurrence of the same blocker [pauses work for an architecture review](.claude/skills/independent-review-loop/SKILL.md#handle-recurring-blockers). Invoke with `/independent-review-loop` in Claude or `$independent-review-loop` in Codex. |
| Behavioral modes | `minimal-coding` applies by default while writing code. Say “stop minimal-coding” to opt out for the session, including delegated edits. Invoke it explicitly to turn it back on.<br>`i-have-adhd` output shaped for a reader with ADHD, invoke with `/i-have-adhd` |

**Claude Code permissions** — the [install template](.claude/settings.json.default) denies reads of private keys, package registry credentials, GitHub CLI and Codex credentials, cloud configuration, and Terraform variable and state files. Both the template and [project settings](.claude/settings.json) deny reads and edits of `.env*` in the working directory and its subdirectories, except `.env.example`. The project also denies reads of `*.sqlite` and `*.db`.

These [file permissions](https://code.claude.com/docs/en/permissions#read-and-edit) do not isolate shell commands. If you already have a global settings file, `install.sh` keeps it by default. To adopt the rules, merge the template's `permissions.deny` entries into your settings, keeping each exception after its matching rule.

## Documentation workflows

The documentation rules in [AGENTS.md](AGENTS.md#documentation) and [CLAUDE.md](CLAUDE.md#documentation) require updates alongside the behavior they describe. They distinguish implemented behavior from agreed requirements and use existing documentation locations.

| Task | Claude Code | Codex |
|---|---|---|
| Generate or update project and feature documentation; check requested capability coverage | [project-docs](.claude/commands/project-docs.md) | [project-docs](.codex/prompts/project-docs.md) |
| Write documentation from implementation and requirement evidence | [docs-agent](.claude/agents/docs-agent.md) | [docs-agent](.codex/agents/docs-agent.toml) |
| Shorten documents while checking preservation of their information | [lossless-doc-compress](.claude/skills/lossless-doc-compress/SKILL.md) | [lossless-doc-compress](.claude/skills/lossless-doc-compress/SKILL.md) |

Compression reports the preservation checks performed and their limits; it cannot certify semantic equivalence. Open Knowledge Format (OKF) is optional and applies only within an adopted or requested scope.

## Installation

### Update or verify only skills

Run these commands from this checkout. Add `--claude-only` or `--codex-only` to select one client.

```bash
./install.sh --check-skills
./install.sh --skills-only
```

`--check-skills` compares the installed packages against this checkout without writing to your home directory. It fails on missing, changed or unexpected package files, different Unix executable permissions, or a missing or duplicate entry for a current package in `~/.just-works-manifest`. A record for a retired package produces a warning. The check leaves unrelated top-level skills alone.

`--skills-only` backs up the selected collections by default, updates their files and ownership records, and verifies the installed files. It leaves agents, instructions, commands, settings, visibility rules and hooks alone. Updates drop records for retired packages that are already absent. Retired packages still on disk stay in the manifest until you remove them or run `./install.sh --skills-only --prune`.

To update automatic selection without a full install, also merge the **Skills** and **Machine learning** sections from [CLAUDE.md](CLAUDE.md#skills) into `~/.claude/CLAUDE.md` and from [AGENTS.md](AGENTS.md#skills) into `~/.codex/AGENTS.md`. For delegated edits, merge the `*-code-writer.md` files from [.claude/agents](.claude/agents/) into `~/.claude/agents/` and the `*-code-writer.toml` files from [.codex/agents](.codex/agents/) into `~/.codex/agents/`. Preserve local instructions and start a fresh session. A skill disabled or set to manual use in your client stays that way.

Skills-only backups go to `~/just-works-backups/skills-only/<timestamp>/`. The shell installer rotates them separately so frequent updates preserve full backups. When runs share a timestamp, each gets its own directory, for example `20260102_030405` and `20260102_030405-000001`. Each counts as one backup. Rotation recognizes numbered directories only if they contain the installer's `.just-works-backup` marker.

Every install that copies skills checks both selected collections before writing and verifies the installed files afterwards. If a check reports an unexpected file, inspect it and move it outside the package if obsolete. For example, a previous manual import of Claude's `goal` into Codex may have left a bridge script and its configuration template in `~/.agents/skills/goal/`. Keep a backup of local edits. The installer never prunes individual files inside a skill.

The installers exclude `msca-*/references/voice-profile.md` and `msca-*/references/*-context.md` from distribution and verification. Existing local copies stay in place and may be included in backups of the collection. Keep new personal materials outside the skill directories.

### Full installation

`install.sh` installs agents, skills, commands, rules, and settings globally to `~/.claude/`, `~/.codex/`, and `~/.agents/skills/`. Before copying, it asks whether to back up the existing destinations to `~/just-works-backups/<timestamp>/`; without a terminal it backs up without asking, and answering "n" or passing `--no-backup` turns backups off. A run that backs up keeps the newest three of these `<timestamp>` directories and deletes older ones; `--keep-backups N` changes the count, `--keep-backups 0` keeps all, and other entries in `~/just-works-backups/` are never touched. An existing `settings.json`, `config.toml`, or `hooks.json` is kept unless you pass `--replace-config`, and entries you added under names this repo doesn't ship are left in place. On each side that runs, `CLAUDE.md` and `CLAUDE-CHAT.md` (Claude) and `AGENTS.md` (Codex) are overwritten — `--skip-config` does not protect them — and so is `statusline-command.sh` unless you pass `--skip-statusline`; all are backed up when backups are on.

### From source

Clone the repository and run `./install.sh`, as in [Quick start](#quick-start). To update: `git pull && ./install.sh` (existing config files are kept; add `--replace-config` to refresh them).

`install.sh` leaves project skill directories unchanged. The former `--repos` option is rejected before installation, including with `--prune` or `--dry-run`. Remove it from saved commands and scripts. `--prune` removes obsolete installer-owned entries from global destinations; it does not clean up copies in projects. Skill-creator evaluation workspaces (`<skill>-workspace/` directories, ignored by Git) are not installed, and `--prune` removes copies that earlier runs installed.

To clean up copies left by earlier installs, compare complete skill directories with the shared source, preserve local changes, and move confirmed copies to a backup outside the project's skill directories. Check that the corresponding global skill is installed before removing its project copy. Keep project-specific skills in place. The [project links in this checkout](docs/architecture.md#module-boundaries) let Codex read the shared source directly.

On Windows, `install.bat` uses the local Node.js CLI for skills and requires Node.js 18 or later for that step. During a full batch install, Node backs up skills under `skills-only/` and the batch script backs up other files separately. Both `install.bat` and `node bin/cli.mjs` support `--skills-only` and `--check-skills`. Windows skips Unix executable permission checks. These installers lack `--prune`, `--replace-config`, backup rotation and the Claude `--personal` refusal. A full install with either can overwrite existing configuration files.

`bootstrap.sh` (upstream's `curl | bash` one-liner) downloads `dynokostya/just-works` and runs that repository's own installer unless `JUST_WORKS_REPO` (set in `bash`'s environment) names another repository; the npm package `@dynokostya/just-works` is upstream's. By default both install upstream, not this fork — use the source checkout above.

### `--personal`

`install.sh` refuses `--personal` for the Claude side and exits before installing anything: it would install this repository's `.claude/settings.json` as `~/.claude/settings.json`, and the installer cannot merge into an existing one. `--personal --codex-only` remains available and installs the opinionated Codex `config.toml` instead of `config.toml.default`:

| `~/.codex/config.toml` (without `--azure`) | Default | `--personal --codex-only` |
|---|---|---|
| Model | `gpt-5.5`, `medium` reasoning effort | not set |
| Sandbox / approvals | not set | `workspace-write`, `approval_policy = "never"` |
| MCP servers | none | Playwright |

Both profiles install the same `hooks.json`, a `Stop` hook that plays a sound with `afplay /System/Library/Sounds/Glass.aiff`; only the personal `config.toml` sets `[features] hooks = true`. `afplay` and that sound file are **macOS-only** — on Linux/Windows swap `afplay` for your player (`paplay`/`aplay` on Linux), or remove the hook.

### Options

`install.sh` accepts:

```bash
--personal              # opinionated profile; refused for the Claude side, use with --codex-only
--azure                 # Codex: Azure OpenAI config instead of the direct OpenAI API
--dry-run               # preview without changes
--skills-only           # update and verify just the selected skill collections
--check-skills          # verify installed packages without updating them
--skip-config           # skip settings.json, config.toml, hooks.json
--skip-statusline       # skip statusline-command.sh
--skip-skills-claude    # skip Claude Code skills
--skip-skills-codex     # skip Codex skills
--claude-only           # skip Codex
--codex-only            # skip Claude
--no-backup             # skip backup prompt, disable backups (for CI/scripts)
--keep-backups N        # keep the newest N installer backups in ~/just-works-backups/ (default 3, 0 keeps all)
--prune                 # delete entries a previous run installed that are gone from the source (tracked in ~/.just-works-manifest)
--replace-config        # overwrite existing settings.json / config.toml / hooks.json (backed up when backups are on)
-h, --help              # show help
```

### Codex Azure config

Azure configs are installed only with `--azure`: `.codex/config/azure/config.toml.default` → `~/.codex/config.toml`, or `.codex/config/azure/config.toml` with `--personal --codex-only --azure`. An existing `~/.codex/config.toml` is kept unless you also pass `--replace-config`.

Then edit the file — replace `<your-resource-name>` with your Azure OpenAI resource and set your environment variable:

```bash
export AZURE_OPENAI_API_KEY="your-key-here"
```

Both Azure templates let the provider read `AZURE_OPENAI_API_KEY` and exclude it from the environment that Codex passes to shell commands. For an existing config, copy the key's `"exclude"` entry from the [template](.codex/config/azure/config.toml.default) into [`shell_environment_policy.filters`](https://learn.chatgpt.com/docs/config-file/config-reference). Migrate any legacy `exclude` or `include_only` arrays in that file to `filters` first. Keep the key out of `shell_environment_policy.set`, which applies after exclusions.

### MCP for Claude Code

MCP servers are configured per-project, not globally. To set up MCP in your project, copy one of two files: `.mcp.json.default` declares no servers, and `.mcp.json` declares the Playwright server.

```bash
cp .mcp.json.default /path/to/your/project/.mcp.json
```
OR
```bash
cp .mcp.json /path/to/your/project/.mcp.json
```

Requires `npx` (Node.js) in your PATH.

## Plugins

This repository is also a Claude Code plugin marketplace named `just-works`, declared in `.claude-plugin/marketplace.json`. It holds two plugins. `install.sh` does not install them; the Claude Code plugin manager does.

| Plugin | What it does |
|---|---|
| `reliability` | Blocks recognised destructive operations and attempts to disable the plugin. Checks Claude edit paths and every source and destination of a Codex `apply_patch` against the same protected paths. If a target is protected or cannot be identified, the whole patch is refused. Repositories can add reviewed-script pinning and protected paths through `.claude/reliability-policy.json`. A guard failure blocks the call. |
| `product-analyst` | Read-only product investigations across PostgreSQL, PostHog and Amazon QuickSight, with evidence records and independent claim verification. Run `/product-analyst:investigate`. Setup and requirements are in [plugins/product-analyst/README.md](plugins/product-analyst/README.md). |

```bash
claude plugin marketplace add vbabenko97/just-works
claude plugin install reliability@just-works
claude plugin install product-analyst@just-works
```

To update a plugin, run `claude plugin marketplace update just-works`, then `claude plugin update reliability@just-works` (or `product-analyst@just-works`), and restart Claude Code. [docs/owner-plugin-procedure.md](docs/owner-plugin-procedure.md) covers updates and rollback for `reliability`.

## Local checks

From the repository root, run `python3 tests/run_checks.py` in your own terminal. It runs the installer, repository policy, plugin source and skill tests in sequence. Use Python 3.10 or later, Git, Node.js 18 or later and Ruby with its standard YAML and JSON libraries.

The [CI workflow](.github/workflows/ci.yml) runs on pull requests and pushes to `main`. It checks the shell scripts and Node.js installer, then runs the same source tests on Ubuntu with Jinja2 installed. See the [test guide](tests/reliability/README.md#exact-command) for local dependencies and checks that need an installed client.

The runner checks file patterns against synthetic paths. To test how the installed Claude Code applies them, run the [separate permissions check](tests/reliability/README.md#claude-code-permissions). Neither check calls a live model.

The [offline comparisons](evals/behavior/README.md) prepare tasks for Claude Code and Codex and score recorded results. They distinguish skill selection from answer quality. Run `python3 tests/skills/test_behavior_evals.py` to check the scorer with synthetic data. The separate [quoted-text experiment](evals/quoted-text-false-positives/README.md) includes a live agent runner that can use quota.

## Project Structure

```
.claude/
  agents/           # Claude Code agent definitions
  skills/           # Source packages for both clients
  commands/         # Multi-step workflows (project-docs, git-sync)
  output-styles/    # Selectable output styles (compressed)
  rules/            # Path-scoped rules that load the matching coding skill
  hooks/            # maintenance_auth.py (owner maintenance check)
  settings.json     # Permissions, hooks, env, MCP toggles
.codex/
  agents/           # Codex custom agent definitions (TOML)
  prompts/          # Codex slash commands (plan-reviewer, ...)
  skills/           # Relative links for local Codex discovery
  skill-overrides/  # Complete Codex replacements for individual packages
  config/azure/     # config.toml.default + config.toml
  hooks.json        # Lifecycle hooks (notification)
.claude-plugin/
  marketplace.json  # Claude Code plugin marketplace (reliability, product-analyst)
plugins/
  reliability/      # Guard hooks, policy layer and their tests
  product-analyst/  # Read-only product investigation plugin
scripts/verify/     # bulk_mutate.py, verify_tree_equivalence.py, policy and maintenance helpers
tests/              # Installer, reliability, /goal and skill tests
evals/              # Offline instruction and skill comparisons, live quoted-text experiment
docs/               # Architecture, plugin procedures and guard notes
install.sh          # Global installer
install.bat         # Older Windows installer
bin/cli.mjs         # npx installer
CLAUDE.md           # Behavioral instructions for Claude Code
CLAUDE-CHAT.md      # Behavioral instructions for claude.ai chat
AGENTS.md           # Behavioral instructions for Codex
UPSTREAM.md         # Upstream intake log and standing decisions
```

`.claude/` and `.codex/` are parallel and independent — use one or both.

## Customization

Add project-specific agents in `.claude/agents/` or `.codex/agents/`. Override skill defaults in your own `CLAUDE.md` or `AGENTS.md`. Extend the deny-list in `.claude/settings.json`.

Add a shared skill once in `.claude/skills/<name>/SKILL.md`. Keep common instructions model-agnostic. Use [client-specific metadata or a complete package override](docs/architecture.md#module-boundaries) when behavior differs. Run [the skills-only update](#update-or-verify-only-skills) to refresh your global copies.

## License

Apache 2.0. The `minimal-coding` skill adapts [ponytail](https://github.com/DietrichGebert/ponytail) under the [MIT License](.claude/skills/minimal-coding/LICENSE).
