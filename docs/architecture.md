# Architecture

## Structure

Two parallel provider directories plus distribution scaffolding:

- `.claude/` holds shared skills and Claude Code agents, rules, commands, hooks, settings, statusline and plans.
- `.codex/` holds Codex skill overrides, project links, agents, prompts, config, hooks and plan reviews.
- `bin/cli.mjs` installs from the local package. Windows also uses its [skill installer](../bin/skills.mjs). The published npm package belongs to upstream.
- `install.sh`, `install.bat` — shell installers for macOS/Linux and Windows
- `CLAUDE.md` / `AGENTS.md` / `CLAUDE-CHAT.md` — shared behavioral guidelines at root
- `.mcp.json` — per-project MCP server declarations (Playwright)

## Module Boundaries

**Agents** (`.claude/agents/`, `.codex/agents/`) — 20 Claude and 17 Codex agents; the three Claude-only ones are the `/goal` roles (`goal-architect`, `goal-implementer`, `goal-security`). The main session makes code edits itself with the matching coding skill. Six language writers take code work that the main session delegates as an independent workstream, such as one of several parallel changes:
- `python-code-writer`, `typescript-code-writer`, `swift-code-writer`, `csharp-code-writer`
- `react-code-writer` (React/Tailwind/shadcn)
- `flutter-code-writer` (Dart/Flutter)

Two more writers take the same kind of delegated workstream for their file types:
- `prompt-writer` (prompts and model instructions for any target)
- `diagrammer` (PlantUML, C4-PlantUML)

The rest are task agents — `reviewer`, `test-runner`, `docs-agent`, `refactor-agent`, `cv-claim-verifier` (read-only factual review of application material) — and a personal-finance set (`personal-cfo-agent`, `risk-officer-agent`, `investment-committee-agent`, `career-capital-agent`).

**Skills** come from [one directory](../.claude/skills/). Each client gets 85 packages. A top-level directory with a `SKILL.md` defines a package. Evaluation workspaces, Python caches, local bridge settings and logs, and personal MSCA reference files stay out of the installation.

Edit shared content once. Keep client metadata with the package. For example, [Claude's frontmatter](../.claude/skills/staged-docs/SKILL.md) and [Codex's invocation policy](../.claude/skills/staged-docs/agents/openai.yaml) each require explicit invocation of `staged-docs`. When the workflow itself differs, put a complete replacement with the same name under the client's `skill-overrides/`. The installer rejects an override without a matching source package or its own `SKILL.md`. [Codex goal](../.codex/skill-overrides/goal/SKILL.md) uses native roles and excludes the [Claude bridge](../.claude/skills/goal/README.md).

The 69 relative directory links under `.codex/skills/` preserve this checkout's existing discovery paths. A new global package needs no project link. Only add one when the package should also appear in this repository's Codex sessions. The installers and npm package use the source directories directly, so installation works on checkouts without symlink support.

The collections cover these tasks.
- coding standards per language
- architecture patterns (DDD, feature-driven)
- lifecycles and state machines (`state-modeling`)
- cross-dialect SQL (`sql-assistant`)
- prompt writing and review (`prompting`, `opus-5-6-prompting`, `claude-science-prompting`)
- ML and document work (`ml-system-design`, `ml-system-design-review`, `ai-stage-gate`, `lossless-doc-compress`, `human-writing`, `staged-docs`; `staged-docs` is manual-only)
- ML experiment discipline (`ml-problem-and-data-audit`, `ml-experiment-protocol`, `ml-provenance-and-handoff`, `scikit-learn`)
- web interface design and predictive usability evaluation (`design`)
- data analysis (`ai-analyst-pipeline`)
- repository cleanup (`repo-professionalizer`)
- Blender 5.2 3D work (the `scenario-blender-expert` router and 12 `scenario-blender-*` specialists)
- selective delegation with `/goal` in Claude Code and `$goal` in Codex
- manual grant drafting and review (`msca-pf-european-2026` and `msca-pf-2026-reviewer` share the [2026 rules](../.claude/skills/msca-pf-european-2026/references/official-rules-2026.md) and read applicant-specific material only from supplied sources)
- personal finance
- job applications (`career-application-builder`, `job-triage`, `interview-drill`)
- GitHub presentation (`github-presentation`, manual-only)
- genealogy (`ex-ussr-kinship-research`)
- demo-video production (`saas-product-demo-production`, `screen-demo-production`, `storyboard-previsualization`, `editing-montage`, `captions-media-accessibility`, `generated-media-qa`, `media-provenance-rights`, `media-qc-delivery`, `short-form-video`, `caption-animation`, `app-demo-agent`, `voice-generation`, `music-generation`, `media-utils`, `demo-video`; `app-demo-agent`, `voice-generation`, `music-generation` and `demo-video` are manual-only)
- domain skills (`ticket-writing`, `sprint-estimation`, `plantuml-diagramming`, `c4-architecture`, `rest-api`)
- behavioral modes (`minimal-coding`, `i-have-adhd`)

**Rules** (`.claude/rules/`) — seven path-scoped rules, one per file-type skill: `python-coding`, `typescript-coding`, `react-coding`, `csharp-coding`, `swift-coding`, `dart-coding` and `sql-assistant`. Claude Code adds a rule's text to a session when the session first reads or writes a file that matches the rule's `paths`, and each rule tells the session to load its skill. The rules exist because a skill's description is listed once, at session start. In the maintainer's saved sessions from November and December 2026 that edited Python in four projects, the skill was loaded in 14 of 131: in 3 of the 4 sessions whose first Python edit came within the first 100 transcript lines, and in 11 of the 127 where it came later. Codex has no path-scoped rules.

**Commands** (`.claude/commands/`, `.codex/prompts/`) — multi-phase workflows:
- `project-docs` — scoped documentation updates: establish scope and sources, gather evidence, reconcile requested coverage, write, and verify
- `git-sync` — sync repos and submodules to default branch
- `plan-reviewer` — Codex-only, reviews plans authored by Claude Opus

Dependency direction: Agents → Skills (declared in the agent definition). Commands → Agents and Skills (referenced in command prompts). Skills may compose (`sprint-estimation` pairs with `ticket-writing`; `ml-system-design` pairs with `ml-system-design-review` and points to `c4-architecture` for diagrams; `c4-architecture` leaves sequence, state and deployment diagrams to `plantuml-diagramming`; `ml-experiment-protocol` starts from the evidence of `ml-problem-and-data-audit` and records runs in the `ml-provenance-and-handoff` format, and `scikit-learn` implements the accepted protocol without changing it). No reverse dependencies.

### Skill selection

The [Claude Code](../CLAUDE.md#skills) and [Codex](../AGENTS.md#skills) instructions ask the model to choose enabled skills for the current step. For example, a design review flags a proposed feature that uses future data. Checking the actual dataset or a suspicious score calls for a separate [data audit](../AGENTS.md#machine-learning). When the task changes, the model can load another skill and reuse instructions it has already read. This requires no extra hook or model call to classify the request.

The main session and both `prompt-writer` agents use [`prompting`](../.claude/skills/prompting/SKILL.md) for model instructions. The target determines which enabled specialist to add. For example, a Codex session writing a prompt for Opus 5.6 also loads `opus-5-6-prompting`. A shared instruction for both clients needs only the common skill. Claude Science research prompts can also use `claude-science-prompting`. Routine delegation and translating a quoted request do not trigger prompt writing.

[Routing tests](../tests/skills/test_skill_routing.py) check each skill's name and description, Codex product restrictions, and the invocation settings for automatic and manual workflows. They check the prompt writers' access to specialists and that code writers' instructions cover the assigned coding level and account for [tools Claude Code withholds](https://code.claude.com/docs/en/sub-agents#restrict-which-tools-a-subagent-can-use) through `disallowedTools`.

The [behavior cases](../evals/behavior/README.md) pair requests with expected actions. The offline scorer checks recorded loads separately from answer quality. A comparison that inserts skill text directly in the request measures only the effect of that text.

To check a live client, start a fresh session and describe the task without naming a skill. Look for a successful Claude Code `Skill` call or a successful Codex read of the matching `SKILL.md`. For a delegated task, also check the agent's preloaded skills and the instructions in the assignment. A catalog entry or a mention in the answer only identifies a candidate. In a separate session, ask for a translation of the same request and check that the original workflow stays idle.

If a skill is missing, check its installation and visibility. In [Claude Code](https://code.claude.com/docs/en/skills), `/skills` saves project choices in `.claude/settings.local.json`. Check `skillOverrides` in `~/.claude/settings.json` for user-wide restrictions. A `user-invocable-only` skill can appear in the command list while absent from the model's list in `/context`. It requires explicit user invocation. In [Codex](https://learn.chatgpt.com/docs/build-skills), check which copy is enabled and look for `policy.allow_implicit_invocation` in that package's `agents/openai.yaml`. A user can restrict a skill even when the shared instructions name it.

Run `codex debug prompt-input` in the project to inspect the initial skill list without calling a model. If a manual skill appears there, check its `agents/openai.yaml`. Codex 0.180.0 [ignores the file](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/ext/skills/src/loader/metadata.rs) when it encounters an unknown product such as `api`, so automatic selection defaults to enabled. Omit `policy.products` unless you need a restriction. To keep a skill available in Codex, include `codex` in any nonempty list. The other [supported products](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/protocol/src/protocol.rs) are `chatgpt` and `atlas`.

## Data Flow

For a code edit, the main session loads the matching coding skill and edits the file itself. Delegated work follows these steps:

1. The main session delegates a task to the agent whose `description` matches it (e.g., one of several parallel Python changes → `python-code-writer`, or a set of diagrams drawn alongside other work → `diagrammer`).
2. The main session includes the selected `minimal-coding` level or `minimal-coding: off` in each coding assignment. Codex writers read enabled skills from the catalog. Claude Code preloads the skills in the agent's YAML frontmatter. For agents without the Skill tool, the main session [passes the relevant instructions](../CLAUDE.md#skills) for any other applicable skills. For example, a React agent handling cancellation and late callbacks needs guidance from `state-modeling`. A documentation agent writing a README needs guidance from `human-writing`.
3. Agent reads target file and project context before editing.
4. Agent edits via `Read`/`Edit`/`Write`/`Bash` tools within declared tool allow-list.
5. The main session marks the task complete per `CLAUDE.md` rule 3.

`project-docs` reads existing documentation and the sources needed for the requested scope. It can delegate independent investigations, maps capabilities to canonical sections when complete coverage is requested, updates those documents, and verifies claims, status labels, and links. Implementation facts and approved requirements remain distinguishable; contradictions are reported.

## Key Patterns

- **Filesystem discipline** — see the shared rules in [AGENTS.md](../AGENTS.md#filesystem-discipline) and [CLAUDE.md](../CLAUDE.md#filesystem-discipline), and the reviewer instructions for [Codex](../.codex/agents/reviewer.toml) and [Claude](../.claude/agents/reviewer.md).
- **Provider-specific agents** use Markdown with YAML frontmatter in `.claude/` and TOML in `.codex/`. Agent definitions remain separate from skill distribution.
- **Description-based selection** — the main session matches delegated work on agent `description` fields, not names. The language writers, `prompt-writer` and `diagrammer` declare delegated workstreams there; `prompt-writer` and `diagrammer` also name their file types. `reviewer` and `test-runner` state when a separate agent is warranted instead of asking to be used proactively.
- **Code edits in the main session** — the main session loads the matching coding skill and edits directly, because a writer agent returns a summary and the detail of its work stays outside the main session's context. A language writer is for an independent workstream. Decided 2026-11-17 after Anthropic's guide on [folding subagents into the main agent loop](https://claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop); no evaluation was run in this repository. On 2026-12-11 the same rule was applied to `prompt-writer` and `diagrammer`, and the `reviewer` and `test-runner` descriptions were narrowed, following Anthropic's article [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/), which reports that requiring delegation raised cost per task by about 55% on its support benchmark; again no evaluation was run here.
- **Skill composition** — `react-code-writer` combines `react-coding`, `typescript-coding`, `tailwind-css-coding` and `shadcn-ui-coding` even when the user opts out of `minimal-coding`.
- **Global skill installation** writes independent files to `~/.claude/skills` and `~/.agents/skills`. Each installer verifies the selected packages and records their top-level names in `~/.just-works-manifest`. [Skills-only installation and verification](../README.md#update-or-verify-only-skills) leave project directories and visibility settings alone. `install.sh` rejects `--repos` before installation.
- **Claude Code file permissions** — the [global install template](../.claude/settings.json.default) and [project settings](../.claude/settings.json) each define their own deny rules. Both protect credentials and restrict edits to environment files. The project also restricts reads of database files. See [permission rules and existing installations](../README.md#whats-inside).
- **Evidence-based documentation** — `project-docs` verifies implementation claims against inspected code, configuration, or runtime interfaces; relevant passing checks corroborate those claims. Intent claims require approved sources. Unsupported claims are omitted or marked as open questions. Requested complete coverage requires reconciling capabilities against substantive documentation, beyond checking links.
- **Personal vs default configs** — `install.sh` uses minimal `.default` configs and keeps existing configs unless `--replace-config` is passed. It refuses `--personal` for Claude before installing anything; `--personal --codex-only` selects the opinionated Codex config. The older `install.bat` and `bin/cli.mjs` have separate behavior; see the [installation guidance](../README.md#installation) before choosing an installer.

## Entry Points

- `bin/cli.mjs` — Node.js installer (the named npm package installs upstream)
- `install.sh`, `install.bat` — clone-and-run installers
- [Claude project-docs](../.claude/commands/project-docs.md), [Codex project-docs](../.codex/prompts/project-docs.md) — documentation workflow
- `.claude/commands/git-sync.md` — multi-repo branch sync
- `.codex/prompts/plan-reviewer.md` — Codex plan review
- `.claude/agents/*.md`, `.codex/agents/*.toml` — agents

---
*Generated: 2026-07-07 | Commit: ef80bb5 · Corrected by hand 2026-09-26: agent and skill counts, mirroring, `src/evals/` removed (never committed) · 2026-09-27: career skills consolidated, counts updated · 2026-10-08: documentation workflows updated · 2026-10-13: ML experiment skills added, counts updated · 2026-10-13: `sql-assistant` added, counts updated · 2026-10-25: `ex-ussr-kinship-research` added, counts updated · 2026-11-04: demo-video production skills added, counts updated · 2026-11-07: `c4-architecture` added, counts updated · 2026-11-07: skill list completed after an audit · 2026-11-07: `doc-coauthoring` removed (no license), counts updated · 2026-11-17: language writers changed from file-type-triggered to delegated workstreams; skill list set as a list; Data Flow, skill composition and deny-list corrected · 2026-12-11: `prompt-writer` and `diagrammer` changed to delegated workstreams; `reviewer` and `test-runner` descriptions narrowed · 2026-12-25: path-scoped rules added; `clean-code-reviewer`, `caveman`, `powerpoint-designer`, `safe-prompt-rewriter`, `skill-creator`, `mcp-builder`, `gpt-6-prompting` and `grok-4-7-prompting` removed; `state-modeling` added, counts updated*
