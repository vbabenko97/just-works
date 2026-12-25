#!/usr/bin/env python3
"""The simple commands in a Bash command line, read by structure.

The rules look for commands: `rm`, `mv`, a redirect, a loop. Matched against the raw
text they also find those words in a commit message, a regular expression, a file name
or a Python program in a here-document, and they miss a command that stands behind
`(`, `then` or `timeout 60`. `steps` returns the commands themselves:

  - quoted text and variables are opaque characters, so nothing in them looks like shell
    syntax. A plain word such as "rm" or '.git' stays as it is, because quoting does not
    change what the shell does with it;
  - a here-document or here-string belongs to the command that reads it;
  - commands inside `$( )`, backticks, `( )`, `{ }`, loops, conditions and functions
    are listed like any other, and wrappers such as `timeout` or `xargs` are removed;
  - a variable is known when the command line gives it one value and that value is known;
  - `$?`, `$$`, `$!`, `$#` and arithmetic are single numbers, and comments are dropped.

`steps` raises Unclear for syntax it does not follow, such as `case` or an array. The
caller then judges the raw text and the parts between separators that can be read.
"""
from __future__ import annotations

import re
import shlex

# Opaque characters are private-use ones. Each stands for an entry in a table of parts.
FIRST_MARK, LAST_MARK = 0x100000, 0x10FFFD
MARK = re.compile("[\U00100000-\U0010fffd]")
OPEN, SPACE, CLOSE, ANY = map(chr, range(FIRST_MARK, FIRST_MARK + 4))
PLAIN_WORD = re.compile(r"[\w./:@%+,=~-]*\Z")
UNQUOTED_WORD = re.compile(r"[\w./:@%+,=~$*?{}\[\]!^-]+\Z")
GLOB = re.compile(r"[*?\[]")
HEREDOC = re.compile(r"<<(-?)[ \t]*(\\?)(['\"]?)([A-Za-z_][\w.-]*)\3(?=[\s;|&<>()]|\Z)")
PARAMETER = re.compile(
    r"\$\{([#!]?)(\w+|[@*])(\[[\w@*]+\])?([-:#%/^,@+=?][^{}`$'\"\\]*)?\}")
VARIABLE = re.compile(r"\$(\w+|[@*])")
SINGLE_NUMBER = re.compile(r"\$[?$!#-]")
ANSI_C = re.compile(r"\$'((?:[^'\\]|\\.)*)'", re.S)
BACKTICKS = re.compile(r"`((?:[^`\\]|\\.)*)`", re.S)
ASSIGNMENT = re.compile(r"([A-Za-z_]\w*)(\+?)=(.*)\Z", re.S)
DESCRIPTOR = re.compile(r"(?:(?<![^\s;&|()])\d+)?[<>]&(?:\d+|-)")
REDIRECT = re.compile(r"(?:(?<!\S)\d+)?(<<<|<<|<>|>>|[<>])")
FUNCTION = re.compile(r"(?<![\w-])([\w-]+)\s*\(\s*\)")
# `case`, the zsh forms `() { }` and `for f (*.txt)`, and GNU parallel.
UNREAD = re.compile(
    r"\(\s*\)|\b(?:for|foreach|select)\s+\w+\s*\(|"
    r"(?:^|[;&|\n({!]|\b(?:do|then|else|if|elif|while|until|time)\s)\s*(?:case|parallel)\s")
LOOP_WORD = re.compile(r"\s*(?:do|done)\s+")

KEYWORDS = {"if", "then", "elif", "else", "fi", "while", "until", "do", "done", "!", "{",
            "}", "function"}
DECLARING = {"export", "local", "declare", "typeset", "readonly"}
SETTING = {"read", "mapfile", "readarray", "getopts", "unset"}
# Commands that run the command named in their arguments, with their options that take
# a value. The ones in AFTER_ONE take one more argument before that command, a time or a
# lock file. The REPEATING ones run it for every item of a list.
WRAPPERS = {"timeout": {"-k", "-s", "--kill-after", "--signal"},
            "gtimeout": {"-k", "-s", "--kill-after", "--signal"},
            "env": {"-u", "-C", "--unset", "--chdir"}, "nice": {"-n", "--adjustment"},
            "time": {"-o", "-f"}, "nohup": set(), "command": set(), "builtin": set(),
            "exec": {"-a"}, "stdbuf": {"-i", "-o", "-e"}, "caffeinate": {"-t", "-w"},
            "noglob": set(), "lockf": {"-t"}, "flock": {"-w", "-E"}, "repeat": set(),
            "xargs": {"-I", "-n", "-P", "-L", "-s", "-E", "-d", "-J", "-R", "-S", "-a",
                      "--max-args", "--max-procs", "--delimiter", "--arg-file"}}
AFTER_ONE = {"timeout", "gtimeout", "lockf", "flock", "repeat"}
REPEATING = {"xargs", "repeat"}
FIND_RUNS = {"-exec", "-execdir", "-ok", "-okdir"}
# A path built from one of these names one place.
KNOWN = {"HOME": "~"} | {name: f"${name}" for name in (
    "PWD", "OLDPWD", "TMPDIR", "USER", "LOGNAME")}
POSITIONS = set("123456789")
ONE_VALUE = {"mktemp", "pwd", "realpath", "dirname", "basename", "date", "whoami", "id",
             "uname", "hostname", "which"}


class Unclear(ValueError):
    """The command uses syntax this reader does not follow."""


class Name(str):
    """A variable name in the table of parts. The output of a command has the name `_`,
    and `${A:-b}` the name `0A`, which no command line can set."""

    quoted = False


class _Reader:
    """Rewrites a command so that only its structure is left in the text. A command that
    is part of no word, as in `$(( $(x) + 1 ))` or a here-document, is put `aside`, as an
    argument of `:`."""

    def __init__(self, text: str, table: list[str], aside: list[str]):
        self.s, self.i = text, 0
        self.out: list[str] = []
        self.table, self.aside = table, aside
        self.waiting: list[tuple[int, str, bool, bool]] = []

    def inner(self, text: str, start: int = 0) -> _Reader:
        reader = _Reader(text, self.table, self.aside)
        reader.i = start
        return reader

    def match(self, pattern: re.Pattern) -> re.Match | None:
        found = pattern.match(self.s, self.i)
        if found:
            self.i = found.end()
        return found

    def mark(self, part: str) -> None:
        if FIRST_MARK + len(self.table) > LAST_MARK:
            raise Unclear("too many quoted parts")
        self.out.append(chr(FIRST_MARK + len(self.table)))
        self.table.append(part)

    def variable(self, name: str, quoted: bool) -> None:
        entry = Name(name)
        entry.quoted = quoted
        self.mark(entry)

    def data(self, text: str) -> None:
        if text and PLAIN_WORD.match(text):
            self.out.append(text)
        elif text:
            self.mark(text)

    def commands(self, end: str = "") -> None:
        depth, word_start = 0, True
        while self.i < len(self.s):
            ch = self.s[self.i]
            if ch == end and not depth:
                self.i += 1
                if self.waiting:
                    raise Unclear("here-document inside a substitution")
                return
            if self.s.startswith("\\\n", self.i):
                self.i += 2
                continue
            if ch == "\\":
                self.data(self.s[self.i + 1:self.i + 2])
                self.i += 2
            elif ch in "'\"":
                self.quotes(ch)
            elif ch in "$`":
                self.expansion()
            elif ch == "#" and word_start:
                newline = self.s.find("\n", self.i)
                self.i = len(self.s) if newline < 0 else newline
            elif self.s.startswith("<<<", self.i):
                self.out.append(" <<< ")
                self.i += 3
            elif self.s.startswith("<<", self.i):
                doc = self.match(HEREDOC)
                if not doc:
                    raise Unclear("here-document delimiter")
                self.waiting.append((len(self.table), doc[4], bool(doc[1]),
                                     bool(doc[2] or doc[3])))
                self.out.append(" << ")
                self.mark("")  # its text is read at the end of the line
                self.out.append(" ")
            elif ch == "\n":
                self.out.append("\n")
                self.i += 1
                self.read_bodies()
            elif self.s.startswith("((", self.i) and self.out[-1:] not in (["<"], [">"]):
                self.i += 2
                self.arithmetic()
            else:
                depth += (ch == "(") - (ch == ")")
                if depth < 0:
                    raise Unclear("unmatched parenthesis")
                if ch == "(" and self.out and self.out[-1][-1:] not in " \t\n;&|(){}<>" \
                        and not self.s.startswith("()", self.i):
                    raise Unclear("array or glob qualifier")
                self.out.append(ch)
                self.i += 1
            word_start = ch in " \t\n;&|("
        if end or depth or self.waiting:
            raise Unclear("unfinished command")

    def quotes(self, quote: str) -> None:
        self.i += 1
        before = len(self.out)
        if quote == '"':
            self.expanding('"')
        else:
            close = self.s.find("'", self.i)
            if close < 0:
                raise Unclear("open quote")
            self.data(self.s[self.i:close])
            self.i = close + 1
        if len(self.out) == before:
            self.mark("")  # an empty argument is still an argument

    def expanding(self, end: str = "") -> None:
        """Text in which the shell expands only `$` and backticks: double quotes,
        arithmetic, or a here-document whose delimiter is not quoted."""
        literal: list[str] = []
        depth = 0
        while self.i < len(self.s):
            ch, after = self.s[self.i], self.s[self.i + 1:self.i + 2]
            if end and not depth and self.s.startswith(end, self.i):
                self.i += len(end)
                self.data("".join(literal))
                return
            if ch in "$`":
                self.data("".join(literal))
                literal = []
                self.expansion(in_quotes=True)
            elif ch == "\\" and after and after in '$`"\\\n':
                literal.append(after.strip("\n"))
                self.i += 2
            else:
                if end == "))":
                    depth += (ch == "(") - (ch == ")")
                    if depth < 0:
                        raise Unclear("not arithmetic")
                literal.append(ch)
                self.i += 1
        if end:
            raise Unclear("open quote")
        self.data("".join(literal))

    def arithmetic(self) -> None:
        inner = self.inner(self.s, self.i)
        inner.expanding("))")
        self.i = inner.i
        self.aside += ["\n: ", *inner.out]
        self.data("0")

    def expansion(self, in_quotes: bool = False) -> None:
        if self.s[self.i] == "`":
            found = self.match(BACKTICKS)
            if not found:
                raise Unclear("open backtick")
            inner = self.inner(re.sub(r"\\([`$\\])", r"\1", found[1]))
            inner.commands()
            self.out += ["$(", *inner.out, ")"]
        elif self.s.startswith("$((", self.i):
            self.i += 3
            self.arithmetic()
        elif self.s.startswith("$(", self.i):
            self.i += 2
            self.out.append("$(")
            self.commands(")")
            self.out.append(")")
        elif self.s.startswith("${", self.i):
            found = self.match(PARAMETER)
            if not found:
                raise Unclear("parameter expansion")
            prefix, name, index, change = found.groups()
            if prefix == "#":
                self.data("0")
            else:
                # Cutting a known value leaves one known value; `${A/x/*}` or `${A:-b}`
                # may put anything there.
                cut = not change or change[0] in "#%^,"
                self.variable(name if cut and not prefix and not index else "0" + name,
                              in_quotes)
        elif not in_quotes and (found := self.match(ANSI_C)):
            self.data(re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m[1], m[1]),
                             found[1], flags=re.S))
        elif self.match(SINGLE_NUMBER):
            self.data("0")
        elif found := self.match(VARIABLE):
            self.variable(found[1], in_quotes)
        else:
            self.mark("$")
            self.i += 1

    def read_bodies(self) -> None:
        waiting, self.waiting = self.waiting, []
        for entry, tag, indented, literal in waiting:
            lines = []
            while self.i < len(self.s):
                newline = self.s.find("\n", self.i)
                newline = len(self.s) if newline < 0 else newline
                line = self.s[self.i:newline]
                self.i = min(newline + 1, len(self.s))
                if (line.lstrip("\t") if indented else line) == tag:
                    break
                lines.append(line)
            self.table[entry] = "\n".join(lines)
            if not literal:
                inner = self.inner(self.table[entry])
                inner.expanding()
                self.aside += ["\n: ", *inner.out]


class Step:
    """One simple command.

    `words` leave out redirects and the wrappers and assignments in front, and `line`
    keeps the wrappers and assignments. `reads` and `writes` are the files it is
    redirected from and to, `empties` those of `writes` it does not append to, `bodies`
    the here-documents and here-strings it reads. `repeated` means it runs once per item
    of a list, `piped` that it reads the output of the command before it, and `outer` is
    the command around the substitution it is in. `inside` names the parentheses around
    it, outermost first. `local` is false for a command that runs in a container or on
    another machine. `shown_later` is true for an assignment whose value is put in
    wherever the variable is used."""

    local = True
    shown_later = False
    outer: Step | None = None

    def __init__(self, words: list[str], line: list[str], redirects: list[tuple[str, str]],
                 repeated: bool, piped: bool, inside: tuple[str, ...],
                 known: dict[str, str], partly: dict[str, str], table: list[str]):
        self.words, self.line = words, line
        self.repeated, self.piped, self.inside = repeated, piped, inside
        self.known, self._shown, self._table = dict(known), {**partly, **known}, table
        self.reads = [word for sign, word in redirects if sign == "<"]
        self.writes = [word for sign, word in redirects if sign in (">", ">>", "<>")]
        self.empties = [word for sign, word in redirects if sign == ">"]
        self.bodies = [self.plain(word) for sign, word in redirects if sign in ("<<", "<<<")]

    @property
    def head(self) -> str:
        return self.plain(self.words[0]).rsplit("/", 1)[-1] if self.words else ""

    def plain(self, word: str) -> str:
        """The word with quoted parts and the values of variables put back, without
        quotes. What is not known in a value stays, as in `out/$1.json`."""
        def part(mark: re.Match) -> str:
            entry = self._table[ord(mark[0]) - FIRST_MARK]
            if isinstance(entry, Name):
                return self._shown.get(entry, f"${entry}")
            return entry
        return MARK.sub(part, word)

    def unknown(self, word: str) -> bool:
        """Whether the word holds a value that nothing in the command line fixes, or one
        with a `*` that the shell expands because the variable is not quoted."""
        return any(name not in self.known or not name.quoted and GLOB.search(self.known[name])
                   for name in _names(word, self._table))

    def text(self, words: list[str] | None = None) -> str:
        """The command as one line of shell, so a rule written for text can judge it."""
        def shown(word: str) -> str:
            plain = self.plain(word)
            return plain if UNQUOTED_WORD.match(plain) else shlex.quote(plain)
        return " ".join([*map(shown, self.words if words is None else words),
                         *(f"< {shown(file)}" for file in self.reads),
                         *(f"> {shown(file)}" for file in self.writes)])


def _names(text: str, table: list[str]) -> list[Name]:
    """The variables in the text."""
    entries = (table[ord(mark) - FIRST_MARK] for mark in MARK.findall(text))
    return [entry for entry in entries if isinstance(entry, Name)]


def _unwrap(words: list[str]) -> tuple[list[str], bool]:
    repeated = False
    while words:
        name = re.sub(r"\A/(?:.*/)?", "", words[0])  # /usr/bin/env, not ./env
        if ASSIGNMENT.match(words[0]):
            words = words[1:]
        elif name in WRAPPERS and (name, *words[1:2]) not in (
                ("env", "-S"), ("command", "-v"), ("command", "-V")):
            repeated = repeated or name in REPEATING
            valued, words = WRAPPERS[name], words[1:]
            while words and (words[0].startswith("-") or ASSIGNMENT.match(words[0])):
                option = words[0]
                # `-0n 10` takes a value too, and `-Ia` holds its own.
                grouped = re.fullmatch(r"-\w{2,}", option) and option[:2] not in valued \
                    and "-" + option[-1] in valued
                words = words[2 if option in valued or grouped else 1:]
            words = words[1:] if name in AFTER_ONE else words
        else:
            break
    return words, repeated


def _output(commands: list[list[str]]) -> str:
    """What a command substitution leaves in the word around it: the text of `cat <<EOF`,
    the command itself when it prints one value, such as `$(mktemp -d)` or
    `$(cd a && pwd)`, else ANY."""
    listed = [split_redirects(words) for words in commands]
    if not listed:
        return ANY
    words, redirects = listed[0]
    if len(listed) == 1 and words == ["cat"] \
            and [sign for sign, _ in redirects] in (["<<"], ["<<<"]):
        return redirects[0][1]
    one = words[:1] and words[0] in ONE_VALUE or words[:2] == ["git", "rev-parse"] \
        if len(listed) == 1 else words[:1] == ["cd"] and [w[:1] for w, _ in listed[1:]] == [["pwd"]]
    text = " ".join(words)
    return OPEN + text.replace(" ", SPACE) + CLOSE if one and not GLOB.search(text) else ANY


def _depth(inside: tuple[str, ...]) -> int:
    """How many of the parentheses belong to a substitution."""
    return sum(not part.startswith("(") for part in inside)


def _parts(text: str) -> list[tuple[list[str], bool, tuple[str, ...]]]:
    """(words, whether they follow a pipe, the parentheses they are in) for each command.
    A command substitution is a part of its own."""
    parts: list[tuple[list[str], bool, tuple[str, ...]]] = []
    around: list[tuple[str, bool, str, int]] = []
    inside: tuple[str, ...] = ()
    pieces, piped, last = "", False, ""

    def finish() -> None:
        words = REDIRECT.sub(r" \1 ", pieces).split()
        if words:
            parts.append((words, piped, inside))

    for piece in re.split(r"([$<>]?\(|[;&|\n)])", text):
        if piece.endswith("("):
            loop = LOOP_WORD.match(pieces)
            if loop:  # what is in the parentheses comes after it
                parts.append((loop[0].split(), piped, inside))
                pieces = pieces[loop.end():]
            around.append((pieces, piped, piece, len(parts)))
            # The commands in `a | (b; c)` read the pipe too.
            pieces, piped = "", piped and piece == "("
            inside += (f"{piece}{len(parts)}",)
        elif piece == ")":
            finish()
            pieces, piped, opened, start = around.pop()
            own = [words for words, _, at in parts[start:] if _depth(at) == _depth(inside)]
            pieces += _output(own) if opened == "$(" \
                else " " if opened == "(" else " /dev/fd/63 "
            inside = inside[:-1]
        elif piece in (";", "&", "|", "\n"):
            finish()
            # `||` and `|&` arrive as two separators with nothing between them.
            piped = piece == "|" and last != "|" or piece == "&" and last == "|" and piped \
                or bool(around) and around[-1][1] and around[-1][2] == "("
            pieces = ""
        else:
            pieces += piece
        last = piece or last
    finish()
    return parts


def split_redirects(words: list[str]) -> tuple[list[str], list[tuple[str, str]]]:
    """(the words that are left, the redirects as pairs of a sign and a file)."""
    kept, redirects, rest = [], [], iter(words)
    for word in rest:
        if word in ("<", ">", ">>", "<>", "<<", "<<<"):
            redirects.append((word, next(rest, "")))
        else:
            kept.append(word)
    return kept, redirects


def steps(command: str, given: dict[str, str] | None = None) -> list[Step]:
    """The commands of a Bash command line. One inside a substitution comes before the
    command around it. An assignment or a loop header is a step without `words`.
    `given` are variables the caller knows the value of."""
    if MARK.search(command):
        raise Unclear("private-use character")
    table: list[str] = ["$(", ",", ")", Name("_")]  # OPEN, SPACE, CLOSE, ANY
    aside: list[str] = []
    reader = _Reader(command.replace("\r\n", "\n"), table, aside)
    reader.commands()
    text = DESCRIPTOR.sub(" ", "".join(reader.out + aside))
    text = re.sub(r">[&|!]", ">", text.replace("&>", " >"))
    text = re.sub(r"([|&])\s*\n\s*", r"\1 ", text)  # `a |` goes on in the next line
    functions = {*FUNCTION.findall(text), *re.findall(r"\bfunction\s+([\w-]+)", text)}
    text = FUNCTION.sub(";", text)
    if UNREAD.search(text):
        raise Unclear("case, parallel or a zsh form")
    parts = _parts(text)

    # A variable whose value turns out not to be known is not known anywhere in the line,
    # because a condition, a function or a subshell decides which value it has.
    doubtful: set[str] = set()
    while True:
        found, unsure = _resolve(parts, functions, table, given or {}, doubtful)
        if unsure <= doubtful:
            return found
        doubtful |= unsure


def _resolve(parts: list[tuple[list[str], bool, tuple[str, ...]]], functions: set[str],
             table: list[str], given: dict[str, str],
             doubtful: set[str]) -> tuple[list[Step], set[str]]:
    """The steps with the values of their variables, and the names of the variables that
    get a value this command line does not show, or a second one."""
    found: list[Step] = []
    known = KNOWN | given
    if functions:  # `$1` is known when every call names its arguments
        known |= {name: f"${name}" for name in POSITIONS - doubtful}
    partly: dict[str, str] = {}  # values with something unknown in them
    used: set[str] = set()
    assigned: set[str] = set(given)
    unsure: set[str] = set()
    # Used by a here-document, a quoted program or `${A:-b}`, where its value is not put in.
    named = set(re.findall(r"\$\{?(\w+)", " ".join(
        f"${part[1:]}" if isinstance(part, Name) and part[:1] == "0" else part
        for part in table)))
    loops, head = 0, ""
    # A function such as `run() { "$@"; }` runs the command in its arguments.
    runs_arguments = any({"@", "*"}.intersection(_names(word, table)) for word in (
        next((w for w in words if w not in KEYWORDS), "") for words, _, _ in parts))

    def split(words: list[str]) -> list[str]:
        """The words, with a variable that holds several in place of itself:
        G="git -C dir"; $G log."""
        listed: list[str] = []
        for word in words:
            entry = table[ord(word) - FIRST_MARK] if MARK.fullmatch(word) else word
            several = isinstance(entry, Name) and not entry.quoted and entry in known \
                and known[entry].split() != [known[entry]]
            listed += known[entry].split() if several else [word]
        return listed

    def add(words: list[str], line: list[str], redirects: list[tuple[str, str]],
            repeated: bool, piped: bool, inside: tuple[str, ...]) -> Step:
        words, wrapped = _unwrap(split(words))
        found.append(Step(words, split(line), redirects, repeated or wrapped, piped, inside,
                          known, partly, table))
        return found[-1]

    def assign(name: str, value: str | None, fixed: bool) -> None:
        first = name not in assigned
        if not fixed or first and name in used or value != known.get(name, value):
            unsure.add(name)
        assigned.add(name)
        known.pop(name, None)
        partly.pop(name, None)
        if fixed and value is not None and name not in doubtful:
            known[name] = value
        elif value is not None and first and name not in used:
            partly[name] = value

    for words, piped, inside in parts:
        if head in ("for", "select") and words[0] != "do":
            raise Unclear("loop without `do`")
        condition = False
        while words and words[0] in KEYWORDS:
            loops = max(0, loops + {"do": 1, "done": -1}.get(words[0], 0))
            condition = condition or words[0] in ("while", "until")
            words = words[2 if words[0] == "function" else 1:]
        words, redirects = split_redirects(words)
        used.update(_names(" ".join(words + [word for _, word in redirects]), table))
        head = words[0] if words else ""
        settings = [w for w in words[head in DECLARING:] if not w.startswith("-")]
        if head == ":" and not redirects:
            continue  # it does nothing, and holds what the reader put aside
        if head in ("for", "select") and "{" in words \
                or head == "[[" and "]]" in words[:-1]:
            raise Unclear("block without `do` or `then`")
        if head in ("for", "select") and len(words) > 1:
            step = add([], words, redirects, False, piped, inside)
            fixed = words[2:3] == ["in"] and not any(
                step.unknown(w) or GLOB.search(w) for w in words[3:])
            assign(words[1], f"${words[1]}", fixed)  # it stands for itself
        elif head in DECLARING or settings and all(map(ASSIGNMENT.match, settings)):
            step = add([], words, redirects, False, piped, inside)
            step.shown_later = bool(settings) and head != "export"  # any program can read it
            for word in settings:
                pair = ASSIGNMENT.match(word) or ASSIGNMENT.match(step.plain(word))
                if pair:
                    name, value = pair[1], step.plain(pair[3])
                    if pair[2]:  # NAME+=value
                        value = known.pop(name) + value if name in known else None
                    assign(name, value, value is not None and not step.unknown(word))
                    step.shown_later = step.shown_later and name in known and name not in named
        elif words or redirects:
            step = add(words, words, redirects, loops > 0 or condition, piped, inside)
            name = step.words[0] if step.words else ""
            if MARK.fullmatch(name) and step.unknown(name) \
                    and not {"@", "*"}.intersection(_names(name, table)):
                raise Unclear("command held in an unknown variable")
            if step.head in SETTING or step.head == "printf" and "-v" in step.words:
                names = list(map(step.plain, step.words[1:]))
                if step.head == "read" and step.bodies and names:  # read -d '' A <<EOF
                    value = step.bodies[-1]
                    assign(names.pop(), value, not re.search(r"[$`]", value))
                for name in names:
                    assign(name, None, False)
            elif step.head in ("source", "."):
                unsure |= assigned
            elif step.head in functions and any(
                    step.unknown(w) or GLOB.search(w) for w in step.words[1:]):
                unsure |= POSITIONS
            if runs_arguments and step.head in functions and step.words[1:]:
                add(step.words[1:], [], [], step.repeated, piped, inside)
            for i, word in enumerate(step.words):
                if word in FIND_RUNS and step.head in ("find", "gfind"):
                    add(step.words[i + 1:], [], [], True, False, inside)
    for i, step in enumerate(found):
        depth = _depth(step.inside)
        if depth:
            step.outer = next((s for s in found[i + 1:] if _depth(s.inside) < depth), None)
    return found, unsure
