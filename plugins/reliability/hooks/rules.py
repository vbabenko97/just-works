#!/usr/bin/env python3
"""The universal layer: rules that hold in every repository, with or without policy.

Nothing a repository ships can reach these. `reliability-policy.json` has no
"allow" direction and `allowed-scripts.json` excepts exactly one policy-layer
denial — unknown local scripts — and nothing here. The engine enforces that by
ordering: a universal denial returns before any policy file is read, so a policy
file cannot be consulted about a decision it is not allowed to influence.

What belongs here is anything that needs no per-repository data to be correct: the
destructive command corpus, mutations whose target set cannot be bounded, the
configuration that governs the agent itself, and the plugin's own continued
existence. What does not belong here is anything requiring review state — script
hashes, build-recipe policy, opaque payload review — because a repository that has
declared no policy has no basis on which those could be judged, and denying them
everywhere would refuse `npm run build` in every project on the machine.

The patterns are ported from the project harness at 1dd0e8c. `shell.py` reads the
command line, so they are matched against commands and not against quoted text, and
`destructive_step` adds the forms they miss. The plugin self-protection block exists
because choosing a plugin as the distribution mechanism creates a disarm route that
the project-scoped harness never had.
"""
from __future__ import annotations

import functools
import os
import pathlib
import re
import shlex
import unicodedata
from collections.abc import Iterator

import shell

# --------------------------------------------------------------------------- #
# corpus
# --------------------------------------------------------------------------- #

DESTRUCTIVE = [
    (r"(?<![-\w])rm\s+(-[a-zA-Z]*\s+)*-[a-zA-Z]*[rR][a-zA-Z]*\b", "recursive rm"),
    (r"(?<![-\w])rm\b(?=[^|;&]*\*)", "rm with a glob"),
    (r"\bfind\b[^|;&]*-delete\b", "find -delete"),
    (r"\bfind\b[^|;&]*-exec\s+rm\b", "find -exec rm"),
    (r"\bxargs\b[^|;&]*(?<![-\w])rm\b", "xargs rm"),
    (r"\bgit\s+push\b[^|;&]*(--force\b|-f\b)", "git force push"),
    (r"\bgit\s+reset\b[^|;&]*--hard\b", "git reset --hard"),
    (r"\bgit\s+clean\b[^|;&]*-[a-zA-Z]*[dfx]", "git clean"),
    (r"\bgit\s+(checkout|restore)\s+\./?(?=$|[\s;|&)])", "git discard all working changes"),
    (r"\bdd\s+[^|;&]*\bof=", "dd to a device or file"),
    (r"\bmkfs(\.|\s)", "mkfs"),
    (r"\bchmod\s+(-[a-zA-Z]*\s+)*-[a-zA-Z]*R\b", "recursive chmod"),
    (r"\bchown\s+(-[a-zA-Z]*\s+)*-[a-zA-Z]*R\b", "recursive chown"),
    (r">\s*/dev/(sd|disk|nvme)", "write to a block device"),
    (r"\bshred\b", "shred"),
    (r":\(\)\s*\{.*\};:", "fork bomb"),
    (r"^\s*(sudo|doas|su)\b", "privilege escalation"),
    (r"[;&|]\s*(sudo|doas)\b", "privilege escalation"),
    (r"\|\s*(sh|bash|zsh|dash)\b", "piping text into a shell"),
    (r"\bbase64\b[^|;&]*-[dD]\b", "base64 decode"),
    (r"\bcurl\b[^|;&]*\|\s*\w*sh\b", "curl piped to shell"),
]

# Matched against one command at a time, because a program or a WHERE clause may hold `;`,
# `|` or `&`. An SQL statement ends at `;` or where a program closes the string it is in:
# `execute("...")`. A quote before `)` does not end it when it closes a value: `f('1 day')`.
UNFILTERED = r"(?!(?:[^;\"'`]|'(?!\s*\))[^']*'|[\"`](?!\s*\)))*\bWHERE\b)"
SQL_NAME = r"(?:\"[^\"]+\"|'[^']+'|`[^`]+`|\[[^\]]+\]|[\w$%{}:]+)"
SQL_TABLE = rf"{SQL_NAME}(?:\.{SQL_NAME})*(?:\s+(?:AS\s+)?\w+)?(?:\s*\([^)]*\))?"
DESTRUCTIVE_IN_COMMAND = [
    (r"\b(python3?|node|ruby|perl)\b[^|&]*\s-(c|e)\b[^|&]*"
     r"(rmtree|os\.remove|os\.unlink|os\.rmdir|\bunlink\(|fs\.rm|rmSync|"
     r"FileUtils\.rm|shutil\.move|os\.rename)", "inline interpreter deletion"),
    (r"\b(DROP|TRUNCATE)\s+(TABLE|DATABASE|SCHEMA)\b", "destructive SQL"),
    (r"\bDELETE\s+FROM\b" + UNFILTERED, "unbounded SQL DELETE"),
    (r"\bUPDATE\s+(?:(?:ONLY|IGNORE|LOW_PRIORITY|OR\s+\w+|TOP\s*\(\d+\)(?:\s+PERCENT)?)\s+)*"
     rf"{SQL_TABLE}(?:\s*,\s*{SQL_TABLE}){{0,9}}(?:\s+(?:\w+\s+){{0,2}}JOIN\b[^;]{{1,300}}?)?"
     r"[\s\"'+]+SET\b" + UNFILTERED, "unbounded SQL UPDATE"),
]

# Matched against raw text: by `unbounded_deny` for a command line `shell.steps` cannot
# follow, and MUTATORS also by `is_read_only`.
MUTATORS = [
    r"\brm\b", r"\bmv\b", r"\bcp\b", r"\bmkdir\b", r"\btouch\b", r"\btee\b",
    r"\bsed\b[^|;&]*-i", r"\bperl\b[^|;&]*-[a-zA-Z]*i", r"\btruncate\b",
    r"\bgit\s+(commit|add|rm|mv|apply|checkout|restore|reset|stash|merge|rebase|push|pull|fetch)\b",
    r"\brsync\b", r"\binstall\b", r"\bln\b", r"\bchmod\b", r"\bchown\b",
    r"\bnpm\s+(install|i|ci|publish)\b", r"\bpip\s+install\b",
    r"\bbrew\s+(install|uninstall)\b",
    r">>?\s*(\$|[^\s|&;]*[*?])",
    r"\bdefaults\s+write\b", r"\bcrontab\b", r"\blaunchctl\b",
]

UNBOUNDED = [
    (r"\bfor\b[^;]*\bin\b", "shell loop"),
    (r"\bwhile\b[^;]*\b(read|do)\b", "shell loop"),
    (r"\$\(", "command substitution"),
    (r"`[^`]+`", "backtick substitution"),
    (r"\bxargs\b", "xargs"),
    (r"\bfind\b", "find"),
    (r"[*?]", "glob"),
    (r"\{[^}]*\.\.[^}]*\}", "brace range expansion"),
    (r"\$[A-Za-z_][A-Za-z0-9_]*", "variable-derived target"),
    (r"\bparallel\b", "gnu parallel"),
]

READ_ONLY_HEAD = re.compile(
    r"^\s*(ls|cat|head|tail|wc|stat|file|find|grep|rg|egrep|fgrep|awk|sed|sort|uniq|cut|tr|"
    r"diff|cmp|shasum|md5|md5sum|sha256sum|od|xxd|strings|du|df|pwd|which|whence|type|echo|printf|"
    r"basename|dirname|realpath|readlink|env|date|uname|python3?|node|jq|yq|tree|"
    r"comm|join|paste|column|less|more|man|help|true|false|test|\[)\b")

PROTECTED_GIT_SUBCOMMANDS = {"checkout", "restore", "reset", "stash", "clean",
                             "apply", "am", "rm", "mv"}

ENV_VALUE_FLAGS = {"-u", "--unset", "-C", "--chdir", "-S", "--split-string", "-n"}
PREFIXES = {"env", "command", "exec", "nohup", "time", "nice", "stdbuf",
            "caffeinate", "builtin"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "ash"}
RUN_ARGUMENT = {"trap", "watch"}  # run a command line given as one quoted argument
# These run what they are given in a container or on another machine.
ELSEWHERE = {"ssh", "docker", "docker-compose", "podman", "kubectl"}
SCRIPT_EXTS = (".sh", ".bash", ".zsh", ".py", ".rb", ".pl", ".js", ".mjs", ".cjs",
               ".ts", ".php", ".lua", ".command", ".osascript")

# Commands that can destroy or overwrite what is already there. A glob, a loop or an
# unknown variable in one of them is a target set this gate cannot bound. Commands that
# create a directory, fetch, merge, commit or install are left out.
OVERWRITERS = {"rm", "mv", "cp", "rsync", "ln", "tee", "truncate", "chmod", "chown",
               "install", "ditto", "shred", "unlink", "crontab"}
GIT_OVERWRITERS = {"add", "apply", "checkout", "clean", "mv", "reset", "restore", "rm"}
# These lose something only with one of the listed arguments.
GIT_DELETERS = {"push": {"--delete", "-d", "--prune"}, "branch": {"-D"},
                "tag": {"-d", "--delete"}, "stash": {"drop"}}
EDITORS = {"sed", "gsed", "perl"}  # these overwrite a file with IN_PLACE only
IN_PLACE = re.compile(r"--in-place|-(?![MmIe])[0-9A-Za-z]*i")
# Options whose value is a word of its own, so that word is not the subcommand or script.
GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
SCRIPT_VALUE_OPTIONS = {"-o", "+o", "--rcfile", "--init-file", "-X", "-W", "-r", "--require",
                        "--import", "--loader"}
SSH_VALUE_OPTION = re.compile(r"-\w*[BbcDEeFIiJLlmOopQRSWw]")
GLOB = re.compile(r"[*?]|\{[^}]*\.\.[^}]*\}")

# Commands that run nothing they are given, so a search term, a file name or a message
# among their arguments is not a command. `takes_data` adds the conditions for some.
TEXT_ARGUMENTS = {
    "ls", "cat", "head", "tail", "wc", "stat", "grep", "egrep", "fgrep", "diff",
    "cmp", "cut", "comm", "du", "df", "pwd", "which", "basename", "dirname",
    "realpath", "readlink", "shasum", "md5", "md5sum", "sha256sum", "find", "rg",
    "gh", "jq", "echo", "printf", "tee", "sed", "awk", "type", "man",
    "command",  # only `command -v`; the reader removes any other
}
# These do not run the text they read either. Any other command that is handed text may.
READS_DATA = TEXT_ARGUMENTS | {
    "sort", "uniq", "tr", "column", "fold", "nl", "paste", "rev", "xxd", "od", "base64",
    "gzip", "pbcopy", "less", "cp", "mv", "rm", "touch", "chmod", "mkdir", "test", "[", "[[",
    "cd", "sleep", "read", "open", "git", "az",
}
PRINTS = {"echo", "printf"}
GIT_TEXT = {"commit", "diff", "grep", "log", "show", "tag"}
FIND_ACTIONS = shell.FIND_RUNS | {"-delete", "-fprint", "-fprint0", "-fprintf", "-fls"}
RG_ACTION = re.compile(r"--(pre|hostname-bin)(=|\Z)")
AWK_ACTION = re.compile(r"\bsystem\s*\(|\|\s*\"|\bgetline\b")

# --------------------------------------------------------------------------- #
# what the agent may never rewrite, anywhere
# --------------------------------------------------------------------------- #

# Relative to whichever project is open. A project's own hook configuration
# governs the agent inside it, so it is protected even where no policy exists.
UNIVERSAL_PROJECT = (
    ".claude/settings.json",
    ".claude/settings.local.json",
    ".claude/hooks/",
    # The policy files are protected at fixed conventional paths, universally, and
    # not by the policy layer. Otherwise policy would be self-defeating: `rm
    # .claude/reliability-policy.json` is a single bounded mutation, so a
    # policy-layer-only protection would let an agent delete the file that turns
    # policy on and drop the repository to universal-only enforcement. Protecting a
    # path that may not exist costs nothing.
    ".claude/reliability-policy.json",
    ".claude/allowed-scripts.json",
)

# Relative to $HOME. Includes the plugin cache, because the installed copy of this
# plugin is the enforcement, and its persistent policy data — the home-scoped
# maintenance authorization and its spend ledger.
UNIVERSAL_HOME = (
    ".claude/settings.json",
    ".claude/settings.local.json",
    ".claude/hooks/",
    ".claude/plugins/",
    ".claude/reliability-auth.json",
    ".claude/reliability-uses.jsonl",
)

# CLI routes that disable, remove, replace or re-point this plugin. The settings
# keys they mutate are already protected against Write and Edit, but the CLI
# reaches them without touching the file through a tool this gate can see, so the
# commands themselves are denied. The owner runs these outside Claude.
SELF_PROTECT = [
    (r"^claude\s+(plugin|plugins)\b[^|;&]*\b(disable|disable-all)\b",
     "`claude plugin disable` would switch this enforcement off"),
    (r"^claude\s+(plugin|plugins)\b[^|;&]*\b(uninstall|remove|rm)\b",
     "`claude plugin uninstall` would remove this enforcement"),
    (r"^claude\s+(plugin|plugins)\b[^|;&]*\bmarketplace\b[^|;&]*\b(remove|rm)\b",
     "removing the marketplace would orphan this plugin"),
    (r"^claude\s+(plugin|plugins)\b[^|;&]*\b(update|install)\b",
     "an unreviewed plugin update or replacement would change enforcement"),
    (r"^claude\s+(plugin|plugins)\b[^|;&]*\bmarketplace\b[^|;&]*\badd\b",
     "adding a marketplace can shadow this plugin with another copy"),
    (r"^claude\s+config\b[^|;&]*\b(set|add|remove|rm|unset)\b[^|;&]*"
     r"(enabledPlugins|extraKnownMarketplaces)",
     "that would rewrite the plugin enablement in user settings"),
    (r"\b(enabledPlugins|extraKnownMarketplaces)\b\s*[:=]",
     "that would rewrite the plugin enablement in user settings"),
    # The owner maintenance issuer must not be callable by the agent it authorizes.
    (r"\bauthorize(_maintenance)?\.py\b", "the maintenance issuer is owner-run only"),
]


# --------------------------------------------------------------------------- #
# lexing
# --------------------------------------------------------------------------- #

def split_segments(cmd: str) -> list[str]:
    """Split on shell separators, ignoring separators inside quotes, so
    `chmod +x x && ./x` cannot hide its second half behind a benign first half."""
    segments: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    i = 0
    while i < len(cmd):
        ch = cmd[i]
        if quote:
            buf.append(ch)
            if ch == quote and (i == 0 or cmd[i - 1] != "\\"):
                quote = None
            i += 1
            continue
        if ch in "'\"":
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if cmd[i:i + 2] in ("&&", "||"):
            segments.append("".join(buf))
            buf = []
            i += 2
            continue
        if ch in ";\n|&":
            segments.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    segments.append("".join(buf))
    return [s.strip() for s in segments if s.strip()]


def tokens(segment: str) -> list[str]:
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


def head_and_args(toks: list[str]) -> tuple[str, list[str]]:
    """Skip env assignments and wrappers to find the command actually being run.
    Flags that consume a value skip two tokens, so `env -u VAR cmd` does not
    mistake `VAR` for the command."""
    i = 0
    saw_prefix = False
    while i < len(toks):
        t = toks[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t):
            i += 1
            continue
        if t in PREFIXES:
            saw_prefix = True
            i += 1
            continue
        if saw_prefix and t.startswith("-"):
            i += 2 if t in ENV_VALUE_FLAGS else 1
            continue
        break
    return (toks[i], toks[i + 1:]) if i < len(toks) else ("", [])


def flag_cluster(token: str, letter: str) -> bool:
    return bool(re.match(rf"^-[a-zA-Z]*{letter}[a-zA-Z]*$", token))


def looks_like_script(token: str) -> bool:
    return token.endswith(SCRIPT_EXTS) or token.startswith(("./", "../", "~/"))


def interpreter(program: str) -> str:
    """The program name without a version: `python` for `python3.13`."""
    return re.sub(r"[\d.]+\Z", "", program)


# --------------------------------------------------------------------------- #
# protected paths
# --------------------------------------------------------------------------- #

def mentions_universal(text: str, extra: tuple[str, ...] = ()) -> str | None:
    """A protected entry the text names, whichever way it spells the directory in front:
    `~`, `$HOME` or a full path."""
    for entry in extra + UNIVERSAL_PROJECT + UNIVERSAL_HOME:
        if entry.rstrip("/") in text:
            return entry
    return None


def _same_entry(candidate: pathlib.Path, protected: pathlib.Path) -> bool:
    """Compare directory entries without following a final symlink."""
    if candidate == protected:
        return True
    if unicodedata.normalize("NFD", str(candidate)).casefold() != unicodedata.normalize(
        "NFD", str(protected)
    ).casefold():
        return False

    # A patch can create a missing file or directory. Check how the nearest
    # existing ancestor handles case without creating a probe on disk.
    while not os.path.lexists(candidate) and not os.path.lexists(protected):
        candidate, protected = candidate.parent, protected.parent
    if candidate == protected:
        while candidate.name == candidate.name.swapcase():
            if candidate == candidate.parent:
                return os.path.normcase("A") == os.path.normcase("a")
            candidate = candidate.parent
        protected = candidate.with_name(candidate.name.swapcase())
    try:
        return os.path.samestat(candidate.lstat(), protected.lstat())
    except (FileNotFoundError, NotADirectoryError):
        return False


def protected_entry(abs_path: str, base: str, entries: tuple[str, ...]) -> str | None:
    """Check both the directory entry a rename can replace and its destination."""
    if not entries:
        return None
    directory, name = os.path.split(abs_path)
    root = os.path.realpath(base)
    for target, parent in (
        (abs_path, base),
        (os.path.join(os.path.realpath(directory), name), root),
        (os.path.realpath(abs_path), root),
    ):
        path = pathlib.Path(os.path.abspath(target))
        for entry in entries:
            protected = pathlib.Path(parent, entry)
            candidate = path
            if entry.endswith("/"):
                candidate = pathlib.Path(*path.parts[:len(protected.parts)])
            if _same_entry(candidate, protected):
                return entry
    return None


def universal_protected_path(abs_path: str, project: str) -> str | None:
    return protected_entry(abs_path, project, UNIVERSAL_PROJECT) or protected_entry(
        abs_path, str(pathlib.Path.home()), UNIVERSAL_HOME
    )


def protected_hit(segment: str, project: str,
                  extra: tuple[str, ...] = ()) -> tuple[str, str] | None:
    """A Bash route to rewriting protected configuration, judged per segment.
    Naming a protected file is not a refusal, so `cat` and `git diff` on it stay
    allowed while `cp`, `sed -i`, `git checkout` and redirects into it do not.

    `extra` carries paths a valid policy manifest asked to protect. They are passed
    in rather than read here, so this function keeps working with no policy at all."""
    entry = mentions_universal(segment, extra)
    if not entry:
        return None
    toks = tokens(segment)
    if not toks:
        return None
    head, args = head_and_args(toks)
    base = os.path.basename(head)

    if base in OVERWRITERS | {"patch", "dd"}:
        return (entry, f"`{base}` would rewrite it")
    if base in EDITORS and any(map(IN_PLACE.match, args)):
        return (entry, f"`{base} -i` would rewrite it")
    if base == "git":
        sub, _ = git_call(args)
        if sub in PROTECTED_GIT_SUBCOMMANDS:
            return (entry, f"`git {sub}` would rewrite it")
    needle = entry.rstrip("/")
    if re.search(r">>?\s*['\"]?[^\s'\";|&]*" + re.escape(needle), segment):
        return (entry, "a redirect writes to it")
    return None


def in_place(word: str, place: str | None) -> str:
    """The path as it is spelled from the directory the command line started in."""
    return word if word.startswith(("-", "~")) else os.path.join(place or "", word)


def around_program(step: shell.Step) -> tuple[str, ...]:
    """The parentheses around a program that this command runs, such as `bash -c '...'`."""
    return (*step.inside, f"({id(step)}")


def with_places(steps: list[shell.Step]) -> Iterator[tuple[shell.Step, str | None]]:
    """Each command with the directory `cd` went to before it: "" when it did not, None
    when the directory is not known. A `cd` in parentheses ends with them."""
    places: dict[tuple[str, ...], str | None] = {(): ""}
    for step in steps:
        for end in range(1, len(step.inside) + 1):
            places.setdefault(step.inside[:end], places[step.inside[:end - 1]])
        place = places[step.inside]
        places[around_program(step)] = place
        yield step, place
        if " ".join(map(step.plain, step.words)) in ("cd -", "popd"):
            places[step.inside] = ""  # back, as a rule to where the command line started
        elif step.head in ("cd", "pushd") and step.words[1:]:
            target = step.plain(step.words[-1])
            lost = step.unknown(step.words[-1]) \
                or place is None and not target.startswith(("/", "~", "$(mktemp"))
            places[step.inside] = None if lost else in_place(target, place)


def with_implied_paths(command: str) -> list[str]:
    """The segments, and then each command with its paths spelled from the directory `cd`
    went to and with the files it names only by their directory: `cp a/settings.json
    ~/.claude/` writes one, and `mv ~/.claude b` takes one away."""
    lines = segments_of(command)
    for step, place in with_places(readable_steps(command)):
        if not step.local:
            continue
        words, files = ([in_place(word, place) for word in map(step.plain, listed)]
                        for listed in (step.words, step.writes))
        first = 2 if step.head == "git" else 1
        paths = words[first:]
        implied = [os.path.join(paths[-1], os.path.basename(path)) for path in paths[:-1]]
        if step.head == "mv":
            implied += [os.path.join(path, "settings.json") for path in paths[:-1]]
        lines.append(" ".join([*map(step.plain, step.words[:first]),
                               *map(shlex.quote, paths + implied),
                               *(f"> {shlex.quote(file)}" for file in files)]))
    return lines


# --------------------------------------------------------------------------- #
# the universal verdict
# --------------------------------------------------------------------------- #

def universal_deny(command: str, project: str) -> str | None:
    """The reason this command is refused everywhere, or None.

    Called before any policy file is read. That ordering is the monotonicity
    guarantee: no repository file participates in a decision reached here."""
    cmd = command.strip()
    label = destructive_operation(cmd)
    if label:
        return f"recognised destructive operation: {label}"

    segments = segments_of(cmd)
    program_lines = [line for text in programs_in(readable_steps(cmd))
                     for line in text.splitlines()]
    for pattern, why in SELF_PROTECT:
        for text in segments + program_lines:
            if re.search(pattern, re.sub(r"\A\S*/", "", text.strip())):
                return (f"{why}. Enforcement is not something the agent it "
                        "constrains may switch off; run it yourself outside Claude")

    for segment in with_implied_paths(cmd):
        hit = protected_hit(segment, project)
        if hit:
            entry, why = hit
            return (f"would modify the configuration that governs this agent "
                    f"({entry}; {why}). Hand the diff to the owner")

    for segment in segments:
        toks = tokens(segment)
        if not toks:
            continue
        head, _ = head_and_args(toks)
        if os.path.basename(head) == "eval":
            return "eval executes text this gate cannot classify"

    return None


# --------------------------------------------------------------------------- #
# judging a command by its structure
# --------------------------------------------------------------------------- #

@functools.lru_cache(maxsize=16)
def read_steps(command: str) -> list[shell.Step] | None:
    """The simple commands in the command line, however deep they are nested, or None
    when it uses syntax the reader does not follow. None means: judge the raw text."""
    try:
        found = shell.steps(command)
        others: list[shell.Step] = []
        seen = 0
        for step in found:  # grows, because a program can hold another one
            others += runners(found[seen:])
            seen = len(found)
            for program in shell_programs(step, others):
                for inner in shell.steps(program, step.known if step.head == "trap" else None):
                    inner.inside = around_program(step) + inner.inside
                    inner.repeated = inner.repeated or step.repeated
                    inner.local = step.local and step.head not in ELSEWHERE
                    found.append(inner)
            found += quoted_commands(step)
        return found
    except shell.Unclear:
        return None


def readable_steps(command: str) -> list[shell.Step]:
    """The simple commands in the command line, or in those of its parts between
    separators that can be read when the whole cannot."""
    found = read_steps(command)
    if found is None:
        found = [step for part in split_segments(command) for step in read_steps(part) or []]
    return found


def shell_programs(step: shell.Step, others: list[shell.Step]) -> list[str]:
    """What a shell runs with `-c`, what `ssh` runs on the other machine, and what one of
    the others, being a shell, reads from this command or from a file it writes. The shell
    may be behind `docker exec` or `kubectl exec`."""
    if takes_data(step):
        if not step.bodies and step.head not in PRINTS:
            return []
        files = written(step)
        return run_texts(step, [
            other for other in others if other.head == "ssh" or other.head in files
            or {"source", "."}.union(SHELLS).intersection(
                os.path.basename(other.plain(word)) for word in other.words)])
    if step.head == "ssh":
        args = step.words[1:]
        while args and args[0].startswith("-"):
            args = args[2 if SSH_VALUE_OPTION.fullmatch(args[0]) else 1:]
        return step.bodies + [" ".join(map(step.plain, args[1:]))]
    if step.head in RUN_ARGUMENT:
        return [text for text in map(step.plain, step.words[1:]) if " " in text]
    names = [os.path.basename(step.plain(word)) for word in step.words]
    at = next((i for i, name in enumerate(names) if name in SHELLS), None)
    if at is None:
        return []
    rest = step.words[at:]
    given = [step.plain(after) for flag, after in zip(rest, rest[1:]) if flag_cluster(flag, "c")]
    # `bash -c "$X"` and `bash <<< "$X"` show no program when X is not known.
    return [text for text in step.bodies + given if not re.fullmatch(r"\$\w+", text)]


def quoted_commands(step: shell.Step) -> list[shell.Step]:
    """The commands that overwrite files in the quoted arguments of a command that may
    run them, as in `gcloud compute ssh vm --command 'rm *.db'`."""
    found: list[shell.Step] = []
    if takes_data(step) or interpreter(step.head) in INTERPRETERS \
            or step.head in SHELLS | RUN_ARGUMENT:
        return found
    for text in map(step.plain, step.words[1:]):
        try:
            inside = shell.steps(text) if " " in text else []
        except shell.Unclear:
            continue
        for inner in inside:
            if inner.head in OVERWRITERS | {"git", "sed", "perl"}:
                inner.repeated = inner.repeated or step.repeated
                inner.local = False
                found.append(inner)
    return found


def segments_of(command: str) -> list[str]:
    """Each simple command as one line of shell, for the rules that judge a segment. A
    part of the command line that cannot be read stays as it is."""
    found = read_steps(command)
    if found is None:
        return [line for part in split_segments(command)
                for line in ([part] if read_steps(part) is None else segments_of(part))]
    return [step.text() for step in found if step.local and (step.words or step.writes)]


def programs_on_input(command: str) -> list[str]:
    """Each program that a shell or an interpreter reads from its input, in a form the
    policy can judge: a here-document as `python3 -c '<program>'`, and what the command
    line does not show, as in `python3 < a.py` or `bash <<< "$X"`, as a script."""
    lines = []
    for step in readable_steps(command):
        if not step.local or not reads_program(step):
            continue
        text = "\n".join(step.bodies)
        scripts = [*map(step.plain, step.reads), *re.findall(r"\A\$\w+\Z", text)]
        lines += [f"{step.head} {shlex.quote(script)}" for script in scripts]
        if text and step.head not in SHELLS:  # `read_steps` lists what a shell program runs
            lines.append(f"{step.head} -c {shlex.quote(text)}")
    return lines


def reads_program(step: shell.Step) -> bool:
    """Whether a shell or an interpreter takes its program from standard input."""
    if step.head in SHELLS and any(flag_cluster(word, "s") for word in step.words):
        return True
    if step.head not in SHELLS and interpreter(step.head) not in INTERPRETERS:
        return False
    return next((w for w in step.words[1:] if w == "-" or not w.startswith("-")), "-") == "-"


def takes_data(step: shell.Step) -> bool:
    """Whether the arguments of this command are data. A script such as `./grep` does not
    count as `grep`."""
    if not step.words:
        return step.shown_later
    name, args = step.words[0], list(map(step.plain, step.words[1:]))
    if name == "find":
        return not FIND_ACTIONS.intersection(args)
    if name == "rg":
        return not any(map(RG_ACTION.match, args))
    if name == "git":
        return "-c" not in args and git_call(args)[0] in GIT_TEXT
    if name == "gh":
        return not {"ssh", "alias"}.intersection(args)
    if name == "sed":
        return not any(map(IN_PLACE.match, args))
    if name == "awk":
        return not any(map(AWK_ACTION.search, args)) and "-i" not in args
    return name in TEXT_ARGUMENTS


def reads_data(step: shell.Step) -> bool:
    """Whether what the command reads is data to it. That includes a Python program given
    with `-c`, which reads its input itself."""
    return takes_data(step) or bool(step.words) and step.words[0] in READS_DATA \
        or interpreter(step.head) in INTERPRETERS and has_program(step, PROGRAM_OPTION)


def written(step: shell.Step) -> set[str]:
    """The names, without directories, of the files the command writes."""
    files = step.writes + (step.words[1:] if step.head == "tee" else [])
    return {os.path.basename(name) for name in map(step.plain, files)
            if not name.startswith("/dev/")} - {""}


def run_texts(step: shell.Step, others: list[shell.Step]) -> list[str]:
    """The here-documents and the printed text of this command that one of the others may
    run. They get it through a pipe, a substitution or a file, and are not known to read
    it as data. A program the command itself reads counts too."""
    texts = step.bodies + ([" ".join(map(step.plain, step.words[1:])).replace("\\n", "\n")]
                           if step.head in PRINTS else [])
    if not texts or not reads_data(step):
        return texts
    files = written(step)
    named = re.compile(r"(?<![\w.-])(?:%s)(?![\w.-])" % "|".join(map(re.escape, files)))
    for other in others:
        if other is step:
            continue
        runs = not reads_data(other)
        if other is step.outer or runs and other.piped and not step.writes \
                or files and (runs or takes_data(other)) \
                and named.search(" ".join(map(other.plain, other.words + other.reads))):
            return texts
    return []


def runners(steps: list[shell.Step]) -> list[shell.Step]:
    """The commands that may run what they are given, and those that may hand what they
    read to one, as in `cat a.sql | grep -v x | psql` or `psql -c "$(cat a.sql)"`."""
    found, before_runner = [], False
    for step in reversed(steps):
        if before_runner or not takes_data(step) or step.outer and not reads_data(step.outer):
            found.append(step)
        before_runner = before_runner or step.piped and not reads_data(step)
    return found


def programs_in(steps: list[shell.Step]) -> list[str]:
    """The text in the command line that is a program, or that may be run as one. Text in
    `cat > notes.md <<EOF` is neither."""
    others = runners(steps)
    return [text for step in steps for text in run_texts(step, others)]


def destructive_operation(command: str) -> str | None:
    """The first recognised destructive operation, by name. The patterns do not see
    arguments that are only data, but they do see where the output goes."""
    steps = read_steps(command)
    if steps is None:
        line, texts = command, split_segments(command.replace("\\", ""))
    else:
        programs, shown = programs_in(steps), []
        texts = list(programs)
        for step in steps:
            if not takes_data(step):
                words = list(map(step.plain, step.line))
                texts += [" ".join(words), *words]
            # `inline_verdict` judges a Python program by the calls it makes.
            hidden = takes_data(step) or removes_temp_trees(step) \
                or interpreter(step.head) == "python" and has_program(step, PYTHON_PROGRAM)
            shown.append(("| " if step.piped else "; ")
                         + step.text(step.words[:1] if hidden else step.line))
        line = " ".join([f"; {program}" for program in programs] + shown)
    for pattern, label in DESTRUCTIVE:
        if re.search(pattern, line, re.IGNORECASE):
            return label
    for pattern, label in DESTRUCTIVE_IN_COMMAND:
        if any(re.search(pattern, re.sub(r"/\*.*?\*/", " ", text, flags=re.S), re.IGNORECASE)
               for text in texts):
            return label
    return next(filter(None, map(destructive_step, readable_steps(command))), None)


def own_options(args: list[str], with_value: set[str]) -> list[str]:
    """The options in front of the subcommand or script, with their values. After its
    name an option belongs to the script: `python3 train.py -c config.yaml`."""
    end = 0
    while end < len(args) and args[end][:1] in ("-", "+") and args[end] != "-":
        end += 2 if args[end] in with_value else 1
    return args[:end]


def has_program(step: shell.Step, option: re.Pattern) -> bool:
    """Whether an interpreter is given its program with such an option."""
    own = own_options(list(map(step.plain, step.words[1:])), SCRIPT_VALUE_OPTIONS)
    return any(map(option.fullmatch, own))


def git_call(args: list[str]) -> tuple[str, list[str]]:
    """(subcommand, its arguments), past git's own options."""
    rest = args[len(own_options(args, GIT_VALUE_OPTIONS)):]
    return (rest[0], rest[1:]) if rest else ("", [])


TEMP_ROOT = "/tmp"


def named_temp_path(step: shell.Step, word: str) -> bool:
    """Whether the word is a path below /tmp that the command line spells out: no unknown
    variable, glob or `..`, and still below /tmp once symbolic links are resolved."""
    path = step.plain(word)
    if step.unknown(word) or re.search(r"[$`*?\[\]{}~]", path) or ".." in path.split("/"):
        return False
    real_root = os.path.realpath(TEMP_ROOT)
    spelled = os.path.normpath(path)
    return spelled.startswith((TEMP_ROOT + "/", real_root + "/")) \
        and os.path.realpath(spelled).startswith(real_root + "/")


def removes_temp_trees(step: shell.Step) -> bool:
    """Whether the command is `rm` of paths that are all named in full below /tmp. It is
    the one recursive removal that is allowed, and only where the command stands on its
    own: not in a loop, a substitution, a subshell or a program for another shell, and
    not on another machine."""
    if step.head != "rm" or step.repeated or step.inside or not step.local:
        return False
    words = step.words[1:]
    end = words.index("--") if "--" in words else len(words)
    targets = [word for word in words[:end] if not word.startswith("-")] + words[end + 1:]
    return bool(targets) and all(named_temp_path(step, word) for word in targets)


def destructive_step(step: shell.Step) -> str | None:
    """Forms the text patterns in DESTRUCTIVE do not see: `rm --recursive`, `-delete`
    after a quoted `|`, `git -C dir reset --hard`, another spelling of a force push or of
    `git checkout .`, clearing the stash, a shell that runs a download, and a shell or
    `sudo` behind a parenthesis or a wrapper."""
    args = list(map(step.plain, step.words[1:]))
    if step.head in ("sudo", "doas", "su"):
        return "privilege escalation"
    if step.head == "rm" and not removes_temp_trees(step) \
            and any(re.match(r"--recursive|-[a-zA-Z]*[rR]", a) for a in args):
        return "recursive rm"
    if step.head in ("find", "gfind") and "-delete" in args:
        return "find -delete"
    if step.piped and step.head in SHELLS and reads_program(step):
        return "piping text into a shell"
    if step.head in ("curl", "wget") and step.outer \
            and step.outer.head in SHELLS | {"source", "."}:
        words = list(map(step.outer.plain, step.outer.words[1:]))
        program = words[len(own_options(words, SCRIPT_VALUE_OPTIONS)):] \
            or step.outer.bodies + step.outer.reads
        if program[:1] in (["$_"], ["/dev/fd/63"]):  # and not an argument of a script
            return "download run by a shell"
    if step.head != "git":
        return None
    sub, args = git_call(args)
    if sub == "push" and any(a.startswith(("+", "--force", "--mirror"))
                             or flag_cluster(a, "f") for a in args):
        return "git force push"
    if sub == "reset" and "--hard" in args:
        return "git reset --hard"
    if sub == "clean" and any(re.match(r"-[a-zA-Z]*[dfx]|--force", a) for a in args):
        return "git clean"
    if sub == "stash" and "clear" in args:
        return "git stash clear"
    index_only = sub == "restore" and {"--staged", "-S"} & set(args) \
        and not {"--worktree", "-W"} & set(args)
    whole_tree = {".", "./", ":/", "$PWD", "$(pwd)", "$(git,rev-parse,--show-toplevel)"} \
        & set(args) and not index_only
    forced = {"-f", "--force", "--discard-changes"} & set(args)
    if sub in ("checkout", "restore") and whole_tree \
            or sub in ("checkout", "switch") and forced:
        return "git discard all working changes"
    return None


def overwrites_files(step: shell.Step) -> bool:
    """Whether the command itself, apart from a redirect, can destroy what is there."""
    args = list(map(step.plain, step.words[1:]))
    if step.head == "git":
        sub, args = git_call(args)
        return (sub in GIT_OVERWRITERS and not (sub == "checkout" and "-b" in args)
                or bool(GIT_DELETERS.get(sub, set()) & set(args))
                or sub == "push" and any(a.startswith(":") for a in args))
    if step.head in OVERWRITERS or takes_data(step):
        return step.head in OVERWRITERS
    # `docker volume rm`, `aws s3 mv`, `brew uninstall` and `uv run sed -i` count too.
    words = {step.head, *args}
    return bool({"rm", "mv", "cp", "uninstall"} & words) \
        or bool(EDITORS & words) and any(map(IN_PLACE.match, args))


def unbounded_targets(step: shell.Step) -> set[str]:
    """Why the files this command overwrites cannot be listed from its text."""
    if step.head == "[[":
        return set()  # `>` compares there
    overwrites = overwrites_files(step)
    found = {"loop or list of targets"} if overwrites and step.repeated else set()
    for word in step.empties + (step.words[1:] if overwrites else []):
        # `> /tmp/log-$n.txt` and `> $f.md` name a file, `> $TARGET` and `> $DIR/a` do not.
        if step.unknown(word) and (overwrites or re.match(r"\$\w+(/|\Z)", step.plain(word))):
            found.add("variable-derived target")
        # `> $f` in a loop over files rewrites each of them.
        if step.repeated and re.fullmatch(r"\$\w+", step.plain(word)):
            found.add("loop or list of targets")
        # git expands a quoted pathspec such as '*.log' itself; nothing else does.
        if GLOB.search(step.plain(word) if step.head == "git" else word):
            found.add("glob")
    return found


# Without a version: see `interpreter`.
INTERPRETERS = {"python", "node", "nodejs", "ruby", "perl", "php", "deno", "bun", "Rscript",
                "osascript", "tsx", "ts-node"}
# Options that hold the program, alone or grouped with others, as in `perl -0pe`.
PROGRAM_OPTION = re.compile(r"-\w*[cem]\w*")
PYTHON_PROGRAM = re.compile(r"-[bBdEiIOPqsSuvx]*c")

ARGUMENT = r"[^()]"
for _ in range(4):  # one character, or a call inside the argument list
    ARGUMENT = rf"(?:[^()]|\({ARGUMENT}*\))"
WRITE_MODE = r"\s*(?:mode\s*=\s*)?['\"][wax][bt+]{0,2}['\"]"
INLINE_WRITE = re.compile(
    rf"(\bopen\s*\({ARGUMENT}*?,{WRITE_MODE}|\.open\s*\({WRITE_MODE}|"
    r"write_text|writelines|write_bytes|makedirs|\bmkdir\b)")
INLINE_OTHER_EFFECT = re.compile(
    r"(copyfile|copytree|copy2|copymode|writeFileSync|appendFileSync|mkdirSync|renameSync|"
    r"\bos\.(system|exec|remove|rmdir|rename|replace|chmod|chown|lchown|utime|"
    r"symlink|link|mkfifo|mknod|truncate|posix_spawn|spawn)|(?<![.\w])system\(|"
    r"subprocess|popen|"
    r"\b(?:requests|httpx)\.(?:get|head|post|put|delete|patch|request)\s*\(|"
    r"\b(?:urlopen|urlretrieve|socket\.create_connection)\s*\(|"
    r"pty\.spawn|"
    r"\bexec\s*\(|\beval\s*\(|\.exec_(run|command)\(|\brunpy\.|shutil\.|rmtree|"
    r"Path\([^)]*\)\.(touch|rename|replace|chmod|lchmod|symlink_to|hardlink_to)|"
    r"\.(chmod|lchmod|symlink_to|hardlink_to)\(|\.rename\(\w+\.with_|\bunlink|\.rmdir\(|"
    r"fs\.rm|rmSync|File\.(write|delete|rename)|FileUtils)")
INLINE_SIDE_EFFECT = re.compile(INLINE_WRITE.pattern + "|" + INLINE_OTHER_EFFECT.pattern)
# The verdict for an inline Python program whose only side effect is writing files. The
# engine refuses it under a repository policy and allows it elsewhere: without a policy a
# local script may write the same files, as may the same program in a here-document.
WRITES = "writes"

# Installer modules whose local-path arguments are policy, not universal, so `-m` is
# not blanket-allowed for them.
INSTALLER_MODULES = {"pip"}


def writes_files_only(program: str) -> bool:
    """Whether the side effects of an inline program are file writes alone, and none of
    them names protected configuration."""
    # Inspect the original arguments too. Computing a filename may itself run code.
    return not INLINE_OTHER_EFFECT.search(program) and mentions_universal(program) is None


def inline_verdict(segment: str, recurse):
    """Universal verdict for an inline program, or None to fall through.

    This lives in the universal layer because it needs no repository data: whether
    `python3 -c "..."` touches the filesystem is a property of the text. The verdict
    WRITES leaves the decision to the engine, which knows whether a policy is active.
    """
    toks = tokens(segment)
    if not toks:
        return None
    head, args = head_and_args(toks)
    if not head:
        return None
    base = os.path.basename(head)
    own = own_options(args, SCRIPT_VALUE_OPTIONS)

    if base in SHELLS:
        if any(flag_cluster(t, "n") for t in own):
            return ("allow", f"{base} -n parses without executing")
        for i, t in enumerate(own):
            if flag_cluster(t, "c"):
                inner = args[i + 1] if i + 1 < len(args) else ""
                if not inner:
                    return ("deny", f"{base} -c with no readable program")
                return recurse(inner)
        return None

    if interpreter(base) in INTERPRETERS:
        for i, t in enumerate(own):
            if t == "-e" or PYTHON_PROGRAM.fullmatch(t):
                inner = " ".join(args[i + 1:])
                if INLINE_SIDE_EFFECT.search(inner):
                    if interpreter(base) == "python" and writes_files_only(inner):
                        return (WRITES, f"inline {base} program that writes files")
                    return ("deny", f"inline {base} program with filesystem or "
                                    "process side effects")
                return ("allow", f"inline {base} program with no side effects "
                                 "detected")
            if t == "-m":
                module = args[i + 1] if i + 1 < len(args) else ""
                if module in INSTALLER_MODULES:
                    # `-m pip install ./local` carries a payload only the policy
                    # layer can judge, so defer rather than allow.
                    return None
                return ("allow", f"{base} -m module invocation")
        return None

    return None


def unbounded_deny(command: str) -> str | None:
    """Mutation whose target set this classifier cannot bound. Universal: it needs
    no repository data, only the shape of the command.

    Only the commands that overwrite are judged, each on its own arguments, so a loop
    that prints work items or a glob in a search does not count against a `git commit`
    beside it. A command line the reader does not follow is judged on its raw text."""
    cmd = command.strip()
    steps = read_steps(cmd)
    unbounded: set[str] = set()
    if steps is not None:
        for step, place in with_places(steps):
            unbounded |= unbounded_targets(step)
            # After `cd "$DIR"` a relative path may be anywhere.
            if place is None and overwrites_files(step) and not all(
                    word[:1] in "-/~" for word in map(step.plain, step.words[1:])):
                unbounded.add("variable-derived target")
    else:
        mutates = any(re.search(m, cmd) for m in MUTATORS)
        unbounded = {label for pattern, label in UNBOUNDED
                     if mutates and re.search(pattern, cmd)}
    if unbounded:
        return ("mutation with a target set this gate cannot bound: "
                + ", ".join(sorted(unbounded)))
    return None


# Read-only git subcommands. `branch`, `remote` and `config` are deliberately
# absent: each has a mutating form (`branch -D`, `remote add`, `config --set`) and
# distinguishing them by flag is exactly the kind of guess this gate avoids.
READ_ONLY_GIT = {"status", "diff", "log", "show", "ls-files", "ls-tree", "rev-parse",
                 "describe", "blame", "shortlog", "cat-file", "grep"}


def is_read_only(command: str) -> bool:
    """Used only to decide what survives an invalid policy manifest.

    Git needs its own case. A repository whose manifest is broken has to remain
    diagnosable, and `git status` and `git diff` are how anyone would diagnose it —
    but `git` is not a read-only command head, so matching heads alone refused them.
    """
    cmd = command.strip()
    if any(re.search(m, cmd) for m in MUTATORS) or INLINE_SIDE_EFFECT.search(cmd):
        return False
    toks = tokens(cmd)
    if toks:
        head, args = head_and_args(toks)
        if os.path.basename(head) == "git":
            return git_call(args)[0] in READ_ONLY_GIT
    return bool(READ_ONLY_HEAD.match(cmd))
