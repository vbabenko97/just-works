#!/usr/bin/env python3
"""shell.steps(): which commands a Bash command line runs, read by structure.

The verdicts in test_bash_corpus depend on this reading. Here the reading itself is
checked: the command words in order, the ones that run once per item of a list, which
values are known, and the syntax the reader must refuse to guess about.
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _fixture import Checks  # noqa: E402

import shell  # noqa: E402

# (command line, the commands in it). `*` marks one that runs for every item of a list,
# `|` one that reads the output of the command before it.
READ = [
    ("rm a && mv b c", ["rm a", "mv b c"]),
    ("(cd /tmp && rm a)", ["cd /tmp", "rm a"]),
    ("f() { rm a; }; f", ["rm a", "f"]),
    ("function f { rm a; }", ["rm a"]),
    ("if test -f a; then rm a; else ls; fi", ["test -f a", "rm a", "ls"]),
    ("timeout -k 5 60 env A=1 rm a", ["rm a"]),
    ("env --unset A rm a", ["rm a"]),
    ("lockf -k -t 5 /tmp/lock time -p rm a", ["rm a"]),
    ("cat a | env bash", ["cat a", "|bash"]),
    ("cat a |\n  bash", ["cat a", "|bash"]),
    ("cat a | (cd b; bash)", ["cat a", "|cd b", "|bash"]),
    ("cat a || bash b", ["cat a", "bash b"]),
    ("ls | xargs -n 1 rm", ["ls", "*|rm"]),
    ("ls | xargs -0n 1 rm", ["ls", "*|rm"]),
    ("ls | xargs -Ia rm a", ["ls", "*|rm a"]),
    ("< a xargs rm", ["*rm < a"]),
    ("2>/dev/null rm a", ["rm a > /dev/null"]),
    ("find . -name x -exec rm {} +", ["find . -name x -exec rm {} +", "*rm {} +"]),
    ("for f in a b; do rm $f; done; ls", ["*rm $f", "ls"]),
    ("for ((i=0; i<3; i++)); do rm a$i; done", ["*rm a$i"]),
    ("while read f; do rm $f; done", ["*read f", "*rm $f"]),
    ("echo $(rm a) b", ["rm a", "echo $_ b"]),
    ("echo `rm a`", ["rm a", "echo $_"]),
    ("echo $(( $(rm a) + 1 ))", ["echo 0", "rm a"]),
    ("diff <(ls a) b", ["ls a", "diff /dev/fd/63 b"]),
    ("cat <((rm a))", ["rm a", "cat /dev/fd/63"]),
    ("a -m \"$(cat <<'EOF'\nb c\nEOF\n)\"", ["cat", "a -m 'b c'"]),
    ("for f in a b; do (rm $f); done", ["*rm $f"]),
    ("C='rm a'; b \"$C\"; b $C", ["b 'rm a'", "b rm a"]),
    ("O=\"a/$1.txt\"; b > \"$O\"", ["b > a/$1.txt"]),
    ("D=/tmp/x; rm $D/a", ["rm /tmp/x/a"]),
    ("D=x; rm \"$D\"_a ${D}b", ["rm x_a xb"]),
    ("rm \"$D/a\"", ["rm $D/a"]),
    ("rm $HOME/a", ["rm ~/a"]),
    ("G='git -C a'; $G log", ["git -C a log"]),
    ("O='-r -f'; rm $O a", ["rm -r -f a"]),
    ("export \"O=b *\"; rm $O", ["rm b *"]),
    ("O=-r; O+=' -f'; rm $O a", ["rm -r -f a"]),
    ("run() { echo \"$1\"; \"$@\"; }; run rm a", ["echo $1", "$@", "run rm a", "rm a"]),
    ("echo 'rm a; ls' # rm b", ["echo 'rm a; ls'"]),
    ("echo a \\\n # rm b", ["echo a"]),
    ("echo \"'$'\"; rm a; echo 'b c'", ["echo ''\"'\"'$'\"'\"''", "rm a", "echo 'b c'"]),
    ("cat <<'EOF' > a\nrm b\nEOF\nls", ["cat > a", "ls"]),
    ("cat <<EOF\n$(rm b)\nEOF", ["cat", "rm b"]),
    ("cat <<EOF\r\nrm a\r\nEOF\r\nls", ["cat", "ls"]),
    ("ls 2>&1 >/dev/null &", ["ls > /dev/null"]),
    ("ls >& a", ["ls > a"]),
    ("echo $((1 + 2)) $? ${A:-x}", ["echo 0 0 $0A"]),
]
UNKNOWN = [
    ("rm $D/a", True), ("D=/tmp; rm $D/a", False), ("D=$(mktemp -d); rm $D/a", False),
    ("D=$(ls); rm $D/a", True), ("D='*'; rm $D", True), ("D='*'; rm \"$D\"", False),
    ("rm $(ls)", True),
    ("rm $HOME/a", False), ("rm \"$(dirname \"$X\")/a\"", True), ("rm '$D'", False),
    ("D=\"$(cd \"$(dirname a/b)\" && pwd)\"; rm $D/a", False),
    ("rm $(realpath *.a)", True),("D=/tmp; rm ${D/t/*}", True), ("D=/tmp; rm ${D%p}", False),
    # another value may win in a condition, a function, a subshell or a loop
    ("D=/tmp; if true; then D=$(ls); fi; rm $D/a", True),
    ("D=$(ls); [ -z \"$D\" ] && D=a; rm $D", True),
    ("[ -z \"$D\" ] && D=a; rm $D", True),
    ("D=a; f() { rm $D; }; D=$(ls); f", True),
    ("D=a; D=$(ls) 2>/dev/null; rm $D", True),
    # commands that set a variable
    ("D=a; read -r D < b; rm $D", True), ("D=a; printf -v D '%s ' *; rm $D", True),
    ("read -r D <<< a; rm $D", False), ("read -r D <<< \"$(ls)\"; rm $D", True),
    ("D=a; . ./b; rm $D", True), ("D=a; D+=$(ls); rm $D", True),
    ("export D=/tmp/x; rm $D/a", False), ("D=a; [ -f b ] && D=c; rm $D", True),
]
UNCLEAR = ["case a in a) rm b;; esac", "echo $(case a in (a) rm b;; esac)",
           "A=(a b); rm ${A[@]}", "echo 'open", "echo $(ls", "ls | parallel rm",
           "ls *(e:'rm a':)", "for f (*.a) rm $f", ":(){ :|:& };:", "echo ${A:-$(rm a)}",
           "let x=1<<3\nrm a\n3", "for f in a b; { rm $f; }"]


def main() -> int:
    check = Checks()
    for command, want in READ:
        got = ["*" * step.repeated + "|" * step.piped + step.text()
               for step in shell.steps(command) if step.words]
        check(got == want, repr(command), f"got {got}, want {want}")
    for command, want in UNKNOWN:
        step = [step for step in shell.steps(command) if step.head == "rm"][-1]
        got = any(map(step.unknown, step.words))
        check(got == want, f"{'unknown' if want else 'known'} target: {command}")
    for command in UNCLEAR:
        try:
            got = [step.text() for step in shell.steps(command)]
        except shell.Unclear:
            got = None
        check(got is None, f"not guessed: {command}", f"read as {got}")
    return check.finish()


if __name__ == "__main__":
    sys.exit(main())
