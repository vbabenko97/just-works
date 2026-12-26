@echo off
setlocal enabledelayedexpansion

set "SCRIPT_DIR=%~dp0"
set "CLAUDE_HOME=%USERPROFILE%\.claude"
set "CODEX_HOME=%USERPROFILE%\.codex"
set "AGENTS_HOME=%USERPROFILE%\.agents"

:: Flags
set "PERSONAL=0"
set "AZURE=0"
set "DRY_RUN=0"
set "CLAUDE_ONLY=0"
set "CODEX_ONLY=0"
set "SKIP_CONFIG=0"
set "SKIP_STATUSLINE=0"
set "SKIP_SKILLS_CLAUDE=0"
set "SKIP_SKILLS_CODEX=0"
set "SKILLS_ONLY=0"
set "CHECK_SKILLS=0"
set "DO_BACKUP=1"

:: Parse arguments
:parse_args
if "%~1"=="" goto :validate
if /i "%~1"=="--personal"    ( set "PERSONAL=1"    & shift & goto :parse_args )
if /i "%~1"=="--azure"       ( set "AZURE=1"       & shift & goto :parse_args )
if /i "%~1"=="--dry-run"     ( set "DRY_RUN=1"     & shift & goto :parse_args )
if /i "%~1"=="--claude-only" ( set "CLAUDE_ONLY=1"  & shift & goto :parse_args )
if /i "%~1"=="--codex-only"  ( set "CODEX_ONLY=1"   & shift & goto :parse_args )
if /i "%~1"=="--skip-config"     ( set "SKIP_CONFIG=1"     & shift & goto :parse_args )
if /i "%~1"=="--skip-statusline" ( set "SKIP_STATUSLINE=1" & shift & goto :parse_args )
if /i "%~1"=="--skip-skills-claude" ( set "SKIP_SKILLS_CLAUDE=1" & shift & goto :parse_args )
if /i "%~1"=="--skip-skills-codex"  ( set "SKIP_SKILLS_CODEX=1"  & shift & goto :parse_args )
if /i "%~1"=="--skills-only" ( set "SKILLS_ONLY=1" & shift & goto :parse_args )
if /i "%~1"=="--check-skills" ( set "CHECK_SKILLS=1" & set "SKILLS_ONLY=1" & shift & goto :parse_args )
if /i "%~1"=="--no-backup"   ( set "DO_BACKUP=0"   & shift & goto :parse_args )
if /i "%~1"=="-h"            goto :usage
if /i "%~1"=="--help"        goto :usage
echo [x] Unknown option: %~1
goto :usage

:validate
if "%CLAUDE_ONLY%"=="1" if "%CODEX_ONLY%"=="1" (
    echo [x] --claude-only and --codex-only are mutually exclusive
    exit /b 1
)
if "%CLAUDE_ONLY%"=="1" set "SKIP_SKILLS_CODEX=1"
if "%CODEX_ONLY%"=="1" set "SKIP_SKILLS_CLAUDE=1"
if "%SKIP_SKILLS_CLAUDE%%SKIP_SKILLS_CODEX%"=="11" if "%SKILLS_ONLY%"=="1" (
    echo [x] No skills selected
    exit /b 1
)

echo just-works installer
echo.

:: --- Interactive: backup prompt ---
if "%DO_BACKUP%"=="1" if "%DRY_RUN%%CHECK_SKILLS%"=="00" (
    set /p "ANSWER=Do you want to create backups? (Y/n) "
    if /i "!ANSWER!"=="n" ( set "DO_BACKUP=0" )
    if /i "!ANSWER!"=="no" ( set "DO_BACKUP=0" )
    echo.
)

:: Use the same package selection, backups and checks as the local Node CLI.
if not "%SKIP_SKILLS_CLAUDE%%SKIP_SKILLS_CODEX%"=="11" (
    set "SKILL_ARGS=--skills-only"
    if "%CHECK_SKILLS%"=="1" set "SKILL_ARGS=--check-skills"
    if "%SKIP_SKILLS_CLAUDE%"=="1" set "SKILL_ARGS=!SKILL_ARGS! --codex-only"
    if "%SKIP_SKILLS_CODEX%"=="1" set "SKILL_ARGS=!SKILL_ARGS! --claude-only"
    if "%DRY_RUN%"=="1" set "SKILL_ARGS=!SKILL_ARGS! --dry-run"
    if "%DO_BACKUP%"=="0" set "SKILL_ARGS=!SKILL_ARGS! --no-backup"
    node "%SCRIPT_DIR%bin\cli.mjs" !SKILL_ARGS! <nul
    if errorlevel 1 exit /b 1
)
if "%SKILLS_ONLY%"=="1" exit /b 0

:: Node handles skill backups. Reserve a separate directory for the other files.
if "%DO_BACKUP%"=="1" (
    call :reserve_backup
    if errorlevel 1 exit /b 1
)

:: --- Claude Code ---
if "%CODEX_ONLY%"=="1" goto :codex

echo Claude Code
call :install_dir "%SCRIPT_DIR%.claude\agents"   "%CLAUDE_HOME%\agents"   "agents"
call :install_dir "%SCRIPT_DIR%.claude\commands"  "%CLAUDE_HOME%\commands" "commands"
call :install_dir "%SCRIPT_DIR%.claude\output-styles"  "%CLAUDE_HOME%\output-styles" "output-styles"
call :install_dir "%SCRIPT_DIR%.claude\rules"     "%CLAUDE_HOME%\rules"    "rules"
if "%PERSONAL%"=="1" call :install_dir "%SCRIPT_DIR%.claude\hooks"     "%CLAUDE_HOME%\hooks"    "hooks"

if "%SKIP_CONFIG%"=="1" (
    echo [+] Skipping settings.json (--skip-config)
) else if "%PERSONAL%"=="1" (
    call :install_file "%SCRIPT_DIR%.claude\settings.json"         "%CLAUDE_HOME%\settings.json" "settings.json (personal)"
) else (
    call :install_file "%SCRIPT_DIR%.claude\settings.json.default" "%CLAUDE_HOME%\settings.json" "settings.json (default)"
)

call :install_file "%SCRIPT_DIR%CLAUDE.md" "%CLAUDE_HOME%\CLAUDE.md" "CLAUDE.md"
call :install_file "%SCRIPT_DIR%CLAUDE-CHAT.md" "%CLAUDE_HOME%\CLAUDE-CHAT.md" "CLAUDE-CHAT.md"
if "%SKIP_STATUSLINE%"=="1" (
    echo [+] Skipping statusline-command.sh (--skip-statusline)
) else (
    call :install_file "%SCRIPT_DIR%.claude\statusline-command.sh" "%CLAUDE_HOME%\statusline-command.sh" "statusline-command.sh"
)
echo.

:: --- Codex ---
:codex
if "%CLAUDE_ONLY%"=="1" goto :summary

echo Codex
call :install_dir  "%SCRIPT_DIR%.codex\agents"  "%CODEX_HOME%\agents"  "agents"
call :install_dir  "%SCRIPT_DIR%.codex\prompts" "%CODEX_HOME%\prompts" "prompts"

if "%SKIP_CONFIG%"=="1" (
    echo [+] Skipping config.toml and hooks.json (--skip-config)
) else if "%AZURE%"=="1" (
    if "%PERSONAL%"=="1" (
        call :install_file "%SCRIPT_DIR%.codex\config\azure\config.toml"         "%CODEX_HOME%\config.toml" "config.toml (azure, personal)"
    ) else (
        call :install_file "%SCRIPT_DIR%.codex\config\azure\config.toml.default" "%CODEX_HOME%\config.toml" "config.toml (azure, default)"
    )
) else (
    if "%PERSONAL%"=="1" (
        call :install_file "%SCRIPT_DIR%.codex\config.toml"         "%CODEX_HOME%\config.toml" "config.toml (personal)"
    ) else (
        call :install_file "%SCRIPT_DIR%.codex\config.toml.default" "%CODEX_HOME%\config.toml" "config.toml (default)"
    )
)
if not "%SKIP_CONFIG%"=="1" (
    if "%PERSONAL%"=="1" (
        call :install_file "%SCRIPT_DIR%.codex\hooks.json"         "%CODEX_HOME%\hooks.json" "hooks.json (personal)"
    ) else (
        call :install_file "%SCRIPT_DIR%.codex\hooks.json.default" "%CODEX_HOME%\hooks.json" "hooks.json (default)"
    )
)

call :install_file "%SCRIPT_DIR%AGENTS.md"       "%CODEX_HOME%\AGENTS.md" "AGENTS.md"
echo.

:: --- Summary ---
:summary
if "%DRY_RUN%"=="1" (
    echo [!] Dry run complete -- no files were modified.
) else (
    echo Done.
    if "%DO_BACKUP%"=="1" echo   Backups:     %BACKUP_DIR%\
    if not "%CODEX_ONLY%"=="1" echo   Claude Code: %CLAUDE_HOME%\
    if not "%CLAUDE_ONLY%"=="1" echo   Codex:       %CODEX_HOME%\
    if not "%CLAUDE_ONLY%"=="1" echo   Skills:      %AGENTS_HOME%\skills\
)
exit /b 0

:: ============================================================
:: Functions
:: ============================================================

:reserve_backup
set "TIMESTAMP=backup"
for /f %%I in ('powershell.exe -NoProfile -NonInteractive -Command "Get-Date -Format yyyyMMdd_HHmmss" 2^>nul') do set "TIMESTAMP=%%I"
set "BACKUP_BASE=%USERPROFILE%\just-works-backups\%TIMESTAMP%"
set "BACKUP_DIR=%BACKUP_BASE%"
if "%DRY_RUN%"=="1" exit /b 0
set /a "SEQ=0"
:reserve_next
mkdir "%BACKUP_DIR%" 2>nul && (
    if %SEQ% GTR 0 type nul > "%BACKUP_DIR%\.just-works-backup"
    exit /b 0
)
if not exist "%BACKUP_DIR%" (
    echo [x] Cannot create backup directory "%BACKUP_DIR%" 1>&2
    exit /b 1
)
if %SEQ% GEQ 999999 exit /b 1
set /a "SEQ+=1"
set "SUFFIX=000000%SEQ%"
set "BACKUP_DIR=%BACKUP_BASE%-%SUFFIX:~-6%"
goto :reserve_next

:prepare_target
:: %~1 = target path (file or dir)
:: Directories are never wholesale-removed: destinations legitimately contain
:: user-owned entries (local skills, personal agents) alongside installed ones.
if not exist "%~1" exit /b 0
if "%DO_BACKUP%"=="1" (
    call :backup_target "%~1"
) else (
    if not exist "%~1\" call :clean_target "%~1"
)
exit /b 0

:backup_target
:: %~1 = target path (file or dir)
if not exist "%~1" exit /b 0
:: Build relative path by stripping USERPROFILE prefix
set "TARGET=%~1"
set "REL_PATH=!TARGET:%USERPROFILE%\=!"
set "BACKUP_PATH=%BACKUP_DIR%\!REL_PATH!"
if "%DRY_RUN%"=="1" (
    echo [!] Would back up: %~1 -^> !BACKUP_PATH!
    exit /b 0
)
:: Ensure backup parent directory exists
for %%F in ("!BACKUP_PATH!") do if not exist "%%~dpF" mkdir "%%~dpF"
if exist "%~1\" (
    xcopy "%~1" "!BACKUP_PATH!" /e /i /y /q >nul
) else (
    copy "%~1" "!BACKUP_PATH!" >nul
)
echo [!] Backed up: %~1 -^> !BACKUP_PATH!
exit /b 0

:clean_target
:: %~1 = target path (file or dir)
if not exist "%~1" exit /b 0
if "%DRY_RUN%"=="1" (
    echo [!] Would remove: %~1
    exit /b 0
)
if exist "%~1\" (
    rmdir /s /q "%~1"
) else (
    del /q "%~1"
)
echo [!] Removed: %~1
exit /b 0

:install_dir
:: %~1 = source dir, %~2 = dest dir, %~3 = label
if not exist "%~1\" (
    echo [!] Source not found, skipping: %~1
    exit /b 0
)
call :prepare_target "%~2"
if "%DRY_RUN%"=="1" (
    echo [+] Would copy: %~1\ -^> %~2\
    exit /b 0
)
if not exist "%~2\" mkdir "%~2"
xcopy "%~1" "%~2" /e /i /y /q >nul
echo [+] Installed: %~3 -^> %~2\
exit /b 0

:install_file
:: %~1 = source file, %~2 = dest file, %~3 = label
if not exist "%~1" (
    echo [!] Source not found, skipping: %~1
    exit /b 0
)
call :prepare_target "%~2"
if "%DRY_RUN%"=="1" (
    echo [+] Would copy: %~1 -^> %~2
    exit /b 0
)
:: Ensure parent directory exists
for %%F in ("%~2") do if not exist "%%~dpF" mkdir "%%~dpF"
copy "%~1" "%~2" >nul
echo [+] Installed: %~3 -^> %~2
exit /b 0

:usage
echo Usage: install.bat [OPTIONS]
echo.
echo Install just-works agents, skills, and commands globally.
echo.
echo Options:
echo   --personal      Use opinionated settings.json (permissions, hooks, sounds)
echo                   Default: minimal settings.json.default
echo   --azure         Use Azure OpenAI config instead of direct OpenAI API
echo   --skip-config      Skip installing settings/config files
echo   --skip-statusline  Skip installing statusline-command.sh
echo   --skip-skills-claude  Skip installing Claude Code skills
echo   --skip-skills-codex   Skip installing Codex skills
echo   --skills-only   Install and verify only skills ^(requires Node.js 18+^)
echo   --check-skills  Verify installed skills without changes
echo   --claude-only   Install only Claude Code files
echo   --codex-only    Install only Codex files
echo   --dry-run       Show what would be installed without making changes
echo   --no-backup     Skip backup prompt, disable backups (for CI/non-interactive)
echo   -h, --help      Show this help message
echo.
echo What gets installed:
echo   %%USERPROFILE%%\.claude\
echo     agents\       Agent definitions (python-code-writer, prompt-writer, ...)
echo     skills\       Coding and prompting standards
echo     commands\     Workflows (project-docs, git-sync)
echo     output-styles\  Selectable output styles (compressed, ...)
echo     rules\        Path-scoped rules that load the matching coding skill
echo     settings.json             Permission and hook configuration
echo     CLAUDE.md                 Global behavioral instructions
echo     statusline-command.sh     Status line script
echo.
echo   %%USERPROFILE%%\.codex\
echo     agents\       Custom agent definitions (python-code-writer, diagrammer, ...)
echo     prompts\      Slash commands (plan-reviewer, project-docs, git-sync)
echo     config.toml   Codex CLI configuration (--azure for Azure OpenAI)
echo     hooks.json    Lifecycle hooks (notification)
echo     AGENTS.md     Global behavioral instructions
echo.
echo   %%USERPROFILE%%\.agents\
echo     skills\       Coding and prompting standards (Codex discovery path)
exit /b 0
