#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_HOME="${HOME}/.claude"
CODEX_HOME="${HOME}/.codex"
AGENTS_HOME="${HOME}/.agents"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
BACKUP_DIR="${HOME}/just-works-backups/${TIMESTAMP}"

# Flags
PERSONAL=false
AZURE=false
DRY_RUN=false
CLAUDE_ONLY=false
CODEX_ONLY=false
SKIP_CONFIG=false
SKIP_STATUSLINE=false
SKIP_SKILLS_CLAUDE=false
SKIP_SKILLS_CODEX=false
DO_BACKUP=true
KEEP_BACKUPS=3
PRUNE=false
REPLACE_CONFIG=false

# Ownership manifest: records every entry this installer has placed into a
# destination, so --prune can distinguish "we shipped this and it is now gone
# from the source" from "the user put this here". Entries never recorded are
# never deleted.
MANIFEST_FILE="${HOME}/.just-works-manifest"
MANIFEST_NEW="$(mktemp)"
MANIFEST_DESTS="$(mktemp)"
trap 'rm -f "$MANIFEST_NEW" "$MANIFEST_DESTS"' EXIT

# Colors
if [[ -t 1 ]]; then
    GREEN='\033[0;32m'
    YELLOW='\033[0;33m'
    RED='\033[0;31m'
    BOLD='\033[1m'
    NC='\033[0m'
else
    GREEN='' YELLOW='' RED='' BOLD='' NC=''
fi

info()  { echo -e "${GREEN}[+]${NC} $*"; }
warn()  { echo -e "${YELLOW}[!]${NC} $*"; }
error() { echo -e "${RED}[x]${NC} $*" >&2; }

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Install just-works agents, skills, and commands globally.

Options:
  --personal      Use opinionated settings (permissions, hooks, sounds)
                  Default: minimal *.default configs
                  Refused for the Claude side: it would install this repository's
                  settings.json as ~/.claude/settings.json and there is no merge.
                  --personal --codex-only remains available.
  --azure         Use Azure OpenAI config instead of direct OpenAI API
  --skip-config      Skip installing settings/config files
  --skip-statusline  Skip installing statusline-command.sh
  --skip-skills-claude  Skip installing Claude Code skills
  --skip-skills-codex   Skip installing Codex skills
  --claude-only   Install only Claude Code files (~/.claude/)
  --codex-only    Install only Codex files (~/.codex/, ~/.agents/)
  --dry-run       Show what would be installed without making changes
  --no-backup     Skip backup prompt, disable backups (for CI/non-interactive)
  --keep-backups N  Keep the newest N backups this installer made in
                  ~/just-works-backups/ (default 3; 0 keeps all). Only its
                  <timestamp> directories are removed; other entries are kept.
  --prune         Delete entries that a previous run of this installer placed
                  in the destination and that no longer exist in the source
                  (tracked in ~/.just-works-manifest). Entries the installer
                  never shipped are always kept and listed, never deleted.
  --replace-config  Overwrite an existing settings.json / config.toml /
                  hooks.json (with backup). By default existing config files
                  are kept, since live configs accumulate machine-local state
                  (otel, plugin disables, agent defaults) the repo cannot know.
  -h, --help      Show this help message

The former --repos option is rejected. Shared skills are installed globally;
project skill directories are reserved for project-specific skills.

What gets installed:
  ~/.claude/
    agents/       Agent definitions (python-code-writer, prompt-writer, ...)
    skills/       Coding and prompting standards
    commands/     Workflows (project-docs, git-sync)
    output-styles/  Selectable output styles (compressed, ...)
    rules/        Path-scoped rules that load the matching coding skill
    settings.json             Permission and hook configuration
    CLAUDE.md                 Global behavioral instructions
    statusline-command.sh     Status line script

  ~/.codex/
    agents/       Custom agent definitions (python-code-writer, diagrammer, ...)
    config.toml   Codex CLI configuration (--azure for Azure OpenAI)
    hooks.json    Lifecycle hooks (notification)
    prompts/      Slash commands (plan-reviewer, project-docs, git-sync)
    AGENTS.md     Global behavioral instructions

  ~/.agents/
    skills/       Coding and prompting standards (Codex discovery path)
EOF
    exit 0
}

# Parse arguments
while [[ $# -gt 0 ]]; do
    case "$1" in
        --personal)    PERSONAL=true; shift ;;
        --azure)       AZURE=true; shift ;;
        --dry-run)     DRY_RUN=true; shift ;;
        --claude-only) CLAUDE_ONLY=true; shift ;;
        --codex-only)  CODEX_ONLY=true; shift ;;
        --skip-config)     SKIP_CONFIG=true; shift ;;
        --skip-statusline) SKIP_STATUSLINE=true; shift ;;
        --skip-skills-claude) SKIP_SKILLS_CLAUDE=true; shift ;;
        --skip-skills-codex)  SKIP_SKILLS_CODEX=true; shift ;;
        --no-backup)   DO_BACKUP=false; shift ;;
        --keep-backups)
            if [[ ! "${2:-}" =~ ^[0-9]+$ ]]; then
                error "--keep-backups needs a non-negative integer, got: ${2:-<none>}"
                exit 1
            fi
            KEEP_BACKUPS=$((10#$2)); shift 2 ;;
        --prune)       PRUNE=true; shift ;;
        --repos)
            error "--repos is no longer supported: shared skills are installed globally."
            error "Run without --repos. Project skill directories will be left unchanged."
            error "Nothing was installed."
            exit 1
            ;;
        --replace-config) REPLACE_CONFIG=true; shift ;;
        -h|--help)     usage ;;
        *) error "Unknown option: $1"; usage ;;
    esac
done

if $CLAUDE_ONLY && $CODEX_ONLY; then
    error "--claude-only and --codex-only are mutually exclusive"
    exit 1
fi

# --- Personal profile precondition (Claude side) ---
# `--personal` installs this repository's .claude/settings.json as the user's own,
# through install_config_file below, and there is no merge anywhere in this script.
# Both directions are wrong:
#
#   no ~/.claude/settings.json    it is created from a repository-specific file —
#                                 this repo's permission allowlist and deny list,
#                                 env pins, statusLine, output style — presented as
#                                 a machine default it was never written to be.
#   an existing one               kept by default, but --replace-config overwrites
#                                 it wholesale, taking the machine-local state a
#                                 live config accumulates (otel routing, plugin
#                                 enables and disables, subagent model defaults,
#                                 per-machine env) that this repository cannot know
#                                 and cannot restore.
#
# This check used to read the settings file and fire only while its hook commands
# resolved through $CLAUDE_PROJECT_DIR, so that packaging the harness portably
# would release the route automatically. That condition was wrong. Project-scoped
# hooks were one of two defects, and moving the harness into a plugin fixes only
# that one: content-driven release would have re-opened --personal at exactly the
# moment the replacement problem was still unfixed. So the refusal is unconditional
# for the Claude side, independent of what the settings file contains, and it stays
# until this installer can merge into an existing settings.json.
#
# Reliability enforcement does not need this route. It ships as the
# reliability@just-works Claude Code plugin, installed per user by the plugin
# manager, which does not touch settings.json at all.
if $PERSONAL && ! $CODEX_ONLY; then
    error "Refusing --personal for the Claude side: it would install this"
    error "repository's settings.json as ~/.claude/settings.json, and this"
    error "installer has no merge for that file."
    error ""
    error "With no user settings.json present, the file is created from a"
    error "repository-specific config — this repo's permission allowlist and deny"
    error "list, env pins, statusLine, output style — none of which is a sane"
    error "machine default. With one present, --replace-config overwrites it"
    error "wholesale, destroying machine-local state the repository cannot know or"
    error "restore: otel routing, plugin enables and disables, subagent model"
    error "defaults, per-machine env."
    error ""
    error "The refusal is unconditional and no longer depends on the settings file's"
    error "contents. Reliability enforcement is distributed as the"
    error "reliability@just-works Claude Code plugin, installed per user by the"
    error "plugin manager, which does not touch settings.json. This route stays"
    error "closed until the installer merges into an existing file instead of"
    error "replacing it."
    error ""
    error "Nothing was installed; ~/.claude/settings.json is unchanged."
    error "Available now: omit --personal (installs settings.json.default, and keeps"
    error "an existing settings.json unless --replace-config), or use"
    error "--personal --codex-only for the Codex side."
    exit 1
fi

# skill-creator writes evaluation runs to <skill>-workspace/ next to the skill.
# .gitignore keeps them out of the repository; the installer keeps them out of
# destinations too, so they are neither copied nor claimed in the manifest.
is_install_excluded() { [[ "$2" == *-workspace && -d "$1/$2" ]]; }

# Choose copy method. Copies are always additive; deletion happens only through
# the manifest-scoped prune in install_dir, so --prune no longer needs rsync.
# copy_dir takes a full copy (backups); install_copy skips excluded entries.
if command -v rsync &>/dev/null; then
    copy_dir() { rsync -a "$1/" "$2/"; }
    install_copy() { rsync -a --exclude='/*-workspace/' "$1/" "$2/"; }
else
    warn "rsync not found — falling back to cp (existing files may be overwritten)"
    copy_dir() { cp -r "$1/." "$2/"; }
    install_copy() {
        local entry
        for entry in "$1"/* "$1"/.[!.]*; do
            [[ -e "$entry" ]] || continue
            is_install_excluded "$1" "${entry##*/}" && continue
            cp -r "$entry" "$2/"
        done
    }
fi

echo -e "${BOLD}just-works installer${NC}"
echo ""

# --- Interactive: backup prompt ---
if ! $DRY_RUN && $DO_BACKUP; then
    if [[ -t 0 ]]; then
        read -rp "Do you want to create backups? (Y/n) " answer
        case "${answer:-Y}" in
            [Yy]*) DO_BACKUP=true ;;
            [Nn]*) DO_BACKUP=false ;;
            *)     DO_BACKUP=true ;;
        esac
    else
        warn "Non-interactive mode detected — backups enabled by default"
    fi
    echo ""
fi

# Backup a file or directory to ~/just-works-backups/<datetime>/
backup_target() {
    local target="$1"
    [[ -e "$target" ]] || return 0
    local rel_path="${target#"$HOME"/}"
    local backup_path="${BACKUP_DIR}/${rel_path}"
    if $DRY_RUN; then
        warn "Would back up: $target -> $backup_path"
    else
        mkdir -p "$(dirname "$backup_path")"
        if [[ -d "$target" ]]; then
            mkdir -p "$backup_path"
            copy_dir "$target" "$backup_path"
        else
            cp "$target" "$backup_path"
        fi
        warn "Backed up: $target -> $backup_path"
    fi
}

# Remove a target before fresh copy (clean install without backup)
clean_target() {
    local target="$1"
    [[ -e "$target" ]] || return 0
    if $DRY_RUN; then
        warn "Would remove: $target"
    else
        rm -rf "$target"
        warn "Removed: $target"
    fi
}

# Prepare a target: backup or clean depending on user choice.
# Directories are never wholesale-removed: destinations legitimately contain
# user-owned entries (local skills, personal agents) alongside installed ones,
# and staleness is handled per-entry by the manifest prune instead.
prepare_target() {
    local target="$1"
    if $DO_BACKUP; then
        backup_target "$target"
    elif [[ -f "$target" ]]; then
        clean_target "$target"
    fi
}

install_dir() {
    local src="$1" dest="$2" label="$3"
    if [[ ! -d "$src" ]]; then
        warn "Source not found, skipping: $src"
        return
    fi
    echo "$dest" >> "$MANIFEST_DESTS"

    # Split destination extras into ours-but-stale (in the manifest, gone from
    # the source) and user-owned (never shipped by us). Only the former is ever
    # a prune candidate.
    local owned="" stale="" extras="" entry
    if [[ -f "$MANIFEST_FILE" ]]; then
        owned="$(awk -v d="${dest}/" 'index($0, d) == 1 { print substr($0, length(d) + 1) }' "$MANIFEST_FILE")"
    fi
    if [[ -d "$dest" ]]; then
        while IFS= read -r entry; do
            [[ -n "$entry" ]] || continue
            [[ -e "${src}/${entry}" ]] && ! is_install_excluded "$src" "$entry" && continue
            if printf '%s\n' "$owned" | grep -Fxq "$entry"; then
                stale="${stale}${entry} "
            else
                extras="${extras}${entry} "
            fi
        done < <(ls "$dest" 2>/dev/null)
    fi
    [[ -n "$extras" ]] && warn "Not managed by this installer, kept in ${dest}: ${extras}"
    if [[ -n "$stale" ]]; then
        if ! $PRUNE; then
            warn "Stale (installed by a previous run, gone from source; use --prune) in ${dest}: ${stale}"
        elif $DRY_RUN; then
            warn "Would prune from ${dest}: ${stale}"
        fi
    fi

    prepare_target "$dest"

    # Prune after the backup so removed entries are still recoverable.
    if $PRUNE && ! $DRY_RUN && [[ -n "$stale" ]]; then
        for entry in $stale; do
            rm -rf "${dest:?}/${entry}"
        done
        warn "Pruned from ${dest}: ${stale}"
    fi
    # Ownership of a stale entry lasts until it is pruned, so a later --prune run
    # can still remove what an earlier run without --prune only reported.
    if ! $PRUNE && [[ -n "$stale" ]]; then
        for entry in $stale; do
            echo "${dest}/${entry}" >> "$MANIFEST_NEW"
        done
    fi

    if $DRY_RUN; then
        info "Would copy: $src/ -> $dest/"
    else
        mkdir -p "$dest"
        install_copy "$src" "$dest"
        info "Installed: $label -> $dest/"
    fi

    # Claim ownership of everything we ship, whether or not this run is dry:
    # only a real run rewrites the manifest (guarded at the end of the script).
    while IFS= read -r entry; do
        [[ -n "$entry" ]] || continue
        is_install_excluded "$src" "$entry" && continue
        echo "${dest}/${entry}" >> "$MANIFEST_NEW"
    done < <(ls "$src" 2>/dev/null)
}

# Config files are kept once they exist: live configs accumulate machine-local
# state (otel routing, plugin disables, subagent defaults) that a repo template
# cannot know about. --replace-config restores the old overwrite behaviour.
install_config_file() {
    local src="$1" dest="$2" label="$3"
    if [[ -f "$dest" ]] && ! $REPLACE_CONFIG; then
        info "Kept existing: $dest (use --replace-config to overwrite)"
        return
    fi
    install_file "$src" "$dest" "$label"
}

install_file() {
    local src="$1" dest="$2" label="$3"
    if [[ ! -f "$src" ]]; then
        warn "Source not found, skipping: $src"
        return
    fi
    prepare_target "$dest"
    if $DRY_RUN; then
        info "Would copy: $src -> $dest"
    else
        mkdir -p "$(dirname "$dest")"
        cp "$src" "$dest"
        info "Installed: $label -> $dest"
    fi
}

# Each backup is a full copy of every destination, tens of MB per run. Keep the
# newest KEEP_BACKUPS of the <timestamp> directories this script creates; other
# entries in ~/just-works-backups/ belong to the user and are never touched.
prune_backups() {
    local root="${HOME}/just-works-backups" keep="$KEEP_BACKUPS" path name excess old
    local names=()
    (( keep > 0 )) || return 0
    [[ -d "$root" ]] || return 0
    for path in "$root"/*; do
        name="${path##*/}"
        if [[ -d "$path" && "$name" =~ ^[0-9]{8}_[0-9]{6}$ ]]; then
            names+=("$name")
        fi
    done
    # A dry run makes no backup of its own; the real run would add one.
    if $DRY_RUN; then
        keep=$((keep - 1))
    fi
    excess=$(( ${#names[@]} - keep ))
    (( excess > 0 )) || return 0
    old="${names[*]:0:excess}"
    if $DRY_RUN; then
        warn "Would remove old installer backups (keeping the newest ${KEEP_BACKUPS}): ${old}"
        return 0
    fi
    for name in "${names[@]:0:excess}"; do
        rm -rf "${root:?}/${name}"
    done
    warn "Removed old installer backups (kept the newest ${KEEP_BACKUPS}): ${old}"
}

# --- Claude Code ---
if ! $CODEX_ONLY; then
    echo -e "${BOLD}Claude Code${NC}"
    install_dir  "${SCRIPT_DIR}/.claude/agents"   "${CLAUDE_HOME}/agents"   "agents"
    if ! $SKIP_SKILLS_CLAUDE; then
        install_dir  "${SCRIPT_DIR}/.claude/skills"    "${CLAUDE_HOME}/skills"   "skills"
    else
        info "Skipping Claude skills (--skip-skills-claude)"
    fi
    install_dir  "${SCRIPT_DIR}/.claude/commands"  "${CLAUDE_HOME}/commands" "commands"
    install_dir  "${SCRIPT_DIR}/.claude/output-styles"  "${CLAUDE_HOME}/output-styles" "output-styles"
    install_dir  "${SCRIPT_DIR}/.claude/rules"     "${CLAUDE_HOME}/rules"    "rules"
    if $PERSONAL; then
        install_dir  "${SCRIPT_DIR}/.claude/hooks"     "${CLAUDE_HOME}/hooks"    "hooks"
    fi

    if ! $SKIP_CONFIG; then
        if $PERSONAL; then
            install_config_file "${SCRIPT_DIR}/.claude/settings.json" "${CLAUDE_HOME}/settings.json" "settings.json (personal)"
        else
            install_config_file "${SCRIPT_DIR}/.claude/settings.json.default" "${CLAUDE_HOME}/settings.json" "settings.json (default)"
        fi
    else
        info "Skipping settings.json (--skip-config)"
    fi

    install_file "${SCRIPT_DIR}/CLAUDE.md" "${CLAUDE_HOME}/CLAUDE.md" "CLAUDE.md"
    install_file "${SCRIPT_DIR}/CLAUDE-CHAT.md" "${CLAUDE_HOME}/CLAUDE-CHAT.md" "CLAUDE-CHAT.md"
    if ! $SKIP_STATUSLINE; then
        install_file "${SCRIPT_DIR}/.claude/statusline-command.sh" "${CLAUDE_HOME}/statusline-command.sh" "statusline-command.sh"
    else
        info "Skipping statusline-command.sh (--skip-statusline)"
    fi
    echo ""
fi

# --- Codex ---
if ! $CLAUDE_ONLY; then
    echo -e "${BOLD}Codex${NC}"
    install_dir  "${SCRIPT_DIR}/.codex/agents"   "${CODEX_HOME}/agents"   "agents"
    install_dir  "${SCRIPT_DIR}/.codex/prompts"  "${CODEX_HOME}/prompts"  "prompts"

    if ! $SKIP_SKILLS_CODEX; then
        install_dir  "${SCRIPT_DIR}/.codex/skills"   "${AGENTS_HOME}/skills"  "skills (-> ~/.agents/)"
    else
        info "Skipping Codex skills (--skip-skills-codex)"
    fi

    if ! $SKIP_CONFIG; then
        if $AZURE; then
            if $PERSONAL; then
                install_config_file "${SCRIPT_DIR}/.codex/config/azure/config.toml" "${CODEX_HOME}/config.toml" "config.toml (azure, personal)"
            else
                install_config_file "${SCRIPT_DIR}/.codex/config/azure/config.toml.default" "${CODEX_HOME}/config.toml" "config.toml (azure, default)"
            fi
        else
            if $PERSONAL; then
                install_config_file "${SCRIPT_DIR}/.codex/config.toml" "${CODEX_HOME}/config.toml" "config.toml (personal)"
            else
                install_config_file "${SCRIPT_DIR}/.codex/config.toml.default" "${CODEX_HOME}/config.toml" "config.toml (default)"
            fi
        fi
        if $PERSONAL; then
            install_config_file "${SCRIPT_DIR}/.codex/hooks.json" "${CODEX_HOME}/hooks.json" "hooks.json (personal)"
        else
            install_config_file "${SCRIPT_DIR}/.codex/hooks.json.default" "${CODEX_HOME}/hooks.json" "hooks.json (default)"
        fi
    else
        info "Skipping config.toml and hooks.json (--skip-config)"
    fi

    install_file "${SCRIPT_DIR}/AGENTS.md"        "${CODEX_HOME}/AGENTS.md" "AGENTS.md"
    echo ""
fi

# --- Manifest rebuild ---
# Keep old entries for destinations this run did not touch (e.g. a --claude-only
# run must not orphan the codex side), replace entries for destinations it did.
if ! $DRY_RUN && [[ -s "$MANIFEST_DESTS" ]]; then
    {
        if [[ -f "$MANIFEST_FILE" ]]; then
            awk 'FNR == NR { d[$0]; next }
                 { for (x in d) if (index($0, x "/") == 1) next; print }' \
                "$MANIFEST_DESTS" "$MANIFEST_FILE"
        fi
        cat "$MANIFEST_NEW"
    } | sort -u > "${MANIFEST_FILE}.tmp" && mv "${MANIFEST_FILE}.tmp" "$MANIFEST_FILE"
fi

if $DO_BACKUP; then
    prune_backups
fi

# --- Summary ---
if $DRY_RUN; then
    echo -e "${YELLOW}Dry run complete — no files were modified.${NC}"
else
    echo -e "${GREEN}Done.${NC}"
    if $DO_BACKUP; then
        echo "  Backups:     ${BACKUP_DIR}/"
    fi
    if ! $CODEX_ONLY; then
        echo "  Claude Code: ${CLAUDE_HOME}/"
    fi
    if ! $CLAUDE_ONLY; then
        echo "  Codex:       ${CODEX_HOME}/"
        echo "  Skills:      ${AGENTS_HOME}/skills/"
    fi
fi
