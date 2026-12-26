#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_HOME="${HOME}/.claude"
CODEX_HOME="${HOME}/.codex"
AGENTS_HOME="${HOME}/.agents"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
BACKUP_ROOT="${HOME}/just-works-backups"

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
SKILLS_ONLY=false
CHECK_SKILLS=false
DO_BACKUP=true
KEEP_BACKUPS=3
PRUNE=false
REPLACE_CONFIG=false

# Ownership manifest: records every entry this installer has placed into a
# destination, so --prune can distinguish "we shipped this and it is now gone
# from the source" from "the user put this here". Entries never recorded are
# never deleted.
MANIFEST_FILE="${HOME}/.just-works-manifest"
WORK="$(mktemp -d)"
trap 'rm -rf "${WORK:?}"' EXIT
MANIFEST_NEW="$WORK/new"
MANIFEST_DESTS="$WORK/destinations"
: > "$MANIFEST_NEW"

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
  --skills-only   Install and verify only skills for the selected clients
  --check-skills  Verify installed skills without changing them
  --claude-only   Install only Claude Code files (~/.claude/)
  --codex-only    Install only Codex files (~/.codex/, ~/.agents/)
  --dry-run       Show what would be installed without making changes
  --no-backup     Skip backup prompt, disable backups (for CI/non-interactive)
  --keep-backups N  Keep the newest N backups (default 3, 0 keeps all).
                  Full and skills-only backups rotate separately.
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
        --skills-only) SKILLS_ONLY=true; shift ;;
        --check-skills) CHECK_SKILLS=true; SKILLS_ONLY=true; shift ;;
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
        *) error "Unknown option: $1"; exit 1 ;;
    esac
done

if $CLAUDE_ONLY && $CODEX_ONLY; then
    error "--claude-only and --codex-only are mutually exclusive"
    exit 1
fi
if $SKILLS_ONLY && { $CODEX_ONLY || $SKIP_SKILLS_CLAUDE; } && { $CLAUDE_ONLY || $SKIP_SKILLS_CODEX; }; then
    error "No skills selected"
    exit 1
fi
if $CHECK_SKILLS && $PRUNE; then
    error "--check-skills cannot prune"
    exit 1
fi
if $SKILLS_ONLY; then BACKUP_ROOT="$BACKUP_ROOT/skills-only"; fi
BACKUP_DIR=""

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
    install_copy() { rsync -ac --exclude='/*-workspace/' "$1/" "$2/"; }
else
    warn "rsync not found — falling back to cp (existing files may be overwritten)"
    copy_dir() { cp -r "$1/." "$2/"; }
    install_copy() {
        local entry
        for entry in "$1"/* "$1"/.[!.]*; do
            [[ -e "$entry" ]] || continue
            is_install_excluded "$1" "${entry##*/}" && continue
            cp -pR "$entry" "$2/"
        done
    }
fi

echo -e "${BOLD}just-works installer${NC}"
echo ""

# --- Interactive: backup prompt ---
if ! $DRY_RUN && ! $CHECK_SKILLS && $DO_BACKUP; then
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

# Reserve one directory per run. Rotation may already have removed the first
# backup in this second, so continue after the highest remaining suffix.
reserve_backup_dir() {
    local base="$BACKUP_ROOT/$TIMESTAMP" path n=0
    mkdir -p "$BACKUP_ROOT"
    for path in "$base"-??????; do
        if [[ -f "$path/.just-works-backup" && "$path" =~ -([0-9]{6})$ ]]; then
            n=$((10#${BASH_REMATCH[1]} + 1))
        fi
    done
    while :; do
        BACKUP_DIR="$base"
        if (( n )); then printf -v BACKUP_DIR '%s-%06d' "$base" "$n"; fi
        if mkdir -m 700 "$BACKUP_DIR" 2>/dev/null; then
            if (( n )); then : > "$BACKUP_DIR/.just-works-backup"; fi
            return 0
        fi
        if [[ ! -e "$BACKUP_DIR" && ! -L "$BACKUP_DIR" ]]; then
            error "Cannot create backup directory: $BACKUP_DIR"
            return 1
        fi
        n=$((n + 1))
    done
}

backup_target() {
    local target="$1"
    [[ -e "$target" ]] || return 0
    if [[ -z "$BACKUP_DIR" ]]; then
        if $DRY_RUN; then BACKUP_DIR="$BACKUP_ROOT/$TIMESTAMP"; else reserve_backup_dir; fi
    fi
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
    local owned="" entry path
    local stale=() extras=()
    if [[ -f "$MANIFEST_FILE" ]]; then
        owned="$(awk -v d="${dest}/" 'index($0, d) == 1 { print substr($0, length(d) + 1) }' "$MANIFEST_FILE")"
    fi
    if [[ -d "$dest" ]]; then
        for path in "$dest"/*; do
            [[ -e "$path" || -L "$path" ]] || continue
            entry="${path##*/}"
            [[ -e "${src}/${entry}" ]] && ! is_install_excluded "$src" "$entry" && continue
            if printf '%s\n' "$owned" | grep -Fxq -- "$entry"; then
                stale+=("$entry")
            else
                extras+=("$entry")
            fi
        done
    fi
    if (( ${#extras[@]} )); then
        warn "Not managed by this installer, kept in ${dest}: ${extras[*]}"
    fi
    if (( ${#stale[@]} )); then
        if ! $PRUNE; then
            warn "Stale (installed by a previous run, gone from source; use --prune) in ${dest}: ${stale[*]}"
        elif $DRY_RUN; then
            warn "Would prune from ${dest}: ${stale[*]}"
        fi
    fi

    prepare_target "$dest"

    # Prune after the backup so removed entries are still recoverable.
    if $PRUNE && ! $DRY_RUN && (( ${#stale[@]} )); then
        for entry in "${stale[@]}"; do
            rm -rf "${dest:?}/${entry}"
        done
        warn "Pruned from ${dest}: ${stale[*]}"
    fi
    # Ownership of a stale entry lasts until it is pruned, so a later --prune run
    # can still remove what an earlier run without --prune only reported.
    if ! $PRUNE && (( ${#stale[@]} )); then
        for entry in "${stale[@]}"; do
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
    for path in "$src"/*; do
        [[ -e "$path" || -L "$path" ]] || continue
        entry="${path##*/}"
        is_install_excluded "$src" "$entry" && continue
        echo "${dest}/${entry}" >> "$MANIFEST_NEW"
    done
}

# A provider override replaces the entire package. Mixing files would, for
# example, ship Claude's Codex CLI bridge with the native Codex goal skill.
prepare_skills() {
    local client="$1" dest="$2" src="$SCRIPT_DIR/.claude/skills"
    local overrides="$SCRIPT_DIR/.$client/skill-overrides" stage="$WORK/$client"
    local path name base rel target
    local packages=() existing=()
    if [[ ! -d "$src" ]] && ! $SKILLS_ONLY; then
        warn "Source not found, skipping: $src"
        return
    fi
    for path in "$overrides"/*; do
        [[ -e "$path" || -L "$path" ]] || continue
        name="${path##*/}"
        if [[ ! -f "$src/$name/SKILL.md" || ! -f "$path/SKILL.md" || -L "$path" ]]; then
            error "Invalid skill override: $path"
            return 1
        fi
    done
    for path in "$src"/*; do
        [[ -f "$path/SKILL.md" ]] || continue
        name="${path##*/}"
        is_install_excluded "$src" "$name" && continue
        base="$src"
        if [[ -d "$overrides/$name" ]]; then base="$overrides"; fi
        # A leading dash would be interpreted as a tar option.
        if [[ "$name" == -* || "$name" == *$'\n'* ]]; then
            error "Invalid skill directory: $path"
            return 1
        fi
        packages+=(-C "$base" "$name")
        if [[ -d "$dest/$name" ]]; then existing+=("$dest/$name"); fi
    done
    if (( ! ${#packages[@]} )); then
        error "No skills in $src"
        return 1
    fi

    # Build outside the checkout. The project discovery links are never inputs.
    mkdir "$stage"
    COPYFILE_DISABLE=1 tar -cf - --exclude=.DS_Store --exclude=__pycache__ \
        --exclude='*.py[co]' --exclude=goal/.gitignore --exclude=goal/router.local.json --exclude=goal/logs \
        --exclude='msca-*/references/*-context.md' --exclude='msca-*/references/voice-profile.md' \
        "${packages[@]}" | tar -xf - -C "$stage"
    find "$stage" -print0 > "$stage.paths"
    while IFS= read -r -d '' path; do
        rel="${path#"$stage"}"
        target="$dest$rel"
        if [[ -L "$path" || -L "$target" || ( ! -f "$path" && ! -d "$path" ) ||
              ( -e "$target" && -d "$path" && ! -d "$target" ) ||
              ( -f "$path" && -e "$target" && ! -f "$target" ) ]]; then
            error "Unsafe skill path or type mismatch: $target"
            return 1
        fi
    done < "$stage.paths"

    # Keep local additions intact. Stop before updating either collection if
    # a shipped package still contains unrecognized files such as old scripts.
    (( ${#existing[@]} )) || return 0
    find "${existing[@]}" -name __pycache__ -prune -o \
        -path "$dest/goal/logs" -prune -o ! -type d -print0 > "$WORK/installed"
    while IFS= read -r -d '' path; do
        rel="${path#"$dest"/}"
        case "$rel" in */.DS_Store|*.py[co]|goal/.gitignore|goal/router.local.json) continue ;; esac
        if [[ "$rel" =~ ^msca-[^/]+/references/([^/]*-context|voice-profile)\.md$ ]]; then continue; fi
        if [[ ! -f "$stage/$rel" ]]; then
            error "Unexpected skill file (kept): $path"
            return 1
        fi
    done < "$WORK/installed"
}

install_skills() {
    local client="$1" dest="$2" stage="$WORK/$1" path target failed=false count=0
    local installed=()
    [[ -d "$stage" ]] || return 0
    if ! $CHECK_SKILLS; then
        install_dir "$stage" "$dest" "$client skills"
        if $DRY_RUN; then return; fi
    fi

    while IFS= read -r -d '' path; do
        [[ -f "$path" ]] || continue
        target="$dest/${path#"$stage"/}"
        if [[ ! -f "$target" ]]; then
            error "Missing: $target"
            failed=true
        elif ! cmp -s "$path" "$target"; then
            error "Content differs: $target"
            failed=true
        elif [[ -x "$path" && ! -x "$target" || ! -x "$path" && -x "$target" ]]; then
            error "Executable flag differs: $target"
            failed=true
        fi
        count=$((count + 1))
    done < "$stage.paths"
    for path in "$stage"/*; do installed+=("$dest/${path##*/}"); done
    if $CHECK_SKILLS; then
        # Without a record, a manually copied skill can look current forever.
        # Retired packages remain recorded for a later --prune.
        printf '%s\n' "${installed[@]}" > "$WORK/expected"
        if [[ ! -f "$MANIFEST_FILE" ]] || ! awk -v prefix="$dest/" '
            NR == FNR { current[$0] = 0; next }
            $0 in current { current[$0]++; next }
            index($0, prefix) == 1 { print "[!] Stale skill record: " $0 }
            END {
                for (path in current) if (current[path] != 1) {
                    print "[!] Expected one ownership record for " path ", found " current[path]
                    failed = 1
                }
                if (failed) exit 1
            }
        ' "$WORK/expected" "$MANIFEST_FILE"; then
            error "Skill ownership differs for $dest in $MANIFEST_FILE"
            failed=true
        fi
    fi
    if $failed; then return 1; fi
    info "Verified $client skills: ${#installed[@]} packages, $count files"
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

# Rotate timestamp directories only within the selected backup root.
prune_backups() {
    local root="$BACKUP_ROOT" keep="$KEEP_BACKUPS" path name excess old
    local names=()
    (( keep > 0 )) || return 0
    [[ -d "$root" ]] || return 0
    for path in "$root"/*; do
        name="${path##*/}"
        [[ -d "$path" && ! -L "$path" ]] || continue
        if ! $DRY_RUN && [[ "$path" == "$BACKUP_DIR" ]]; then continue; fi
        # Legacy backups use a bare timestamp. A numeric suffix alone cannot
        # establish ownership of an existing directory.
        if [[ "$name" =~ ^[0-9]{8}_[0-9]{6}$ ||
              ( "$name" =~ ^[0-9]{8}_[0-9]{6}-[0-9]{6}$ && -f "$path/.just-works-backup" ) ]]; then
            names+=("$name")
        fi
    done
    # Reserve one slot for this run, even if the system clock moved backwards.
    keep=$((keep - 1))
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

# Check both selected collections before changing either one.
if ! $CODEX_ONLY && ! $SKIP_SKILLS_CLAUDE; then
    prepare_skills claude "$CLAUDE_HOME/skills"
fi
if ! $CLAUDE_ONLY && ! $SKIP_SKILLS_CODEX; then
    prepare_skills codex "$AGENTS_HOME/skills"
fi
install_skills claude "$CLAUDE_HOME/skills"
install_skills codex "$AGENTS_HOME/skills"
if $CHECK_SKILLS; then exit 0; fi

# --- Claude Code ---
if ! $CODEX_ONLY && ! $SKILLS_ONLY; then
    echo -e "${BOLD}Claude Code${NC}"
    install_dir  "${SCRIPT_DIR}/.claude/agents"   "${CLAUDE_HOME}/agents"   "agents"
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
if ! $CLAUDE_ONLY && ! $SKILLS_ONLY; then
    echo -e "${BOLD}Codex${NC}"
    install_dir  "${SCRIPT_DIR}/.codex/agents"   "${CODEX_HOME}/agents"   "agents"
    install_dir  "${SCRIPT_DIR}/.codex/prompts"  "${CODEX_HOME}/prompts"  "prompts"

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
    } | sort -u > "${MANIFEST_FILE}.tmp"
    mv "${MANIFEST_FILE}.tmp" "$MANIFEST_FILE"
fi

if $DO_BACKUP && [[ -n "$BACKUP_DIR" ]]; then
    prune_backups
fi

# --- Summary ---
if $DRY_RUN; then
    echo -e "${YELLOW}Dry run complete — no files were modified.${NC}"
else
    echo -e "${GREEN}Done.${NC}"
    if [[ -n "$BACKUP_DIR" ]]; then
        echo "  Backups:     ${BACKUP_DIR}/"
    fi
    if ! $SKILLS_ONLY && ! $CODEX_ONLY; then
        echo "  Claude Code: ${CLAUDE_HOME}/"
    fi
    if ! $SKILLS_ONLY && ! $CLAUDE_ONLY; then
        echo "  Codex:       ${CODEX_HOME}/"
        echo "  Skills:      ${AGENTS_HOME}/skills/"
    fi
fi
