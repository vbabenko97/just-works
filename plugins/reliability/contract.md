# Reliability contract

Delivered to every subagent at start. A repository can add text of its own by declaring
`contract` in `.claude/reliability-policy.json`; it cannot replace this text or stop its
delivery. In every repository a subagent's tool calls are refused until its delivery is
on record.

Explore and Plan do not read CLAUDE.md, so for them this is the only copy of the
rules they get.

## What is refused everywhere, in every repository

These are not negotiable by repository policy, and no maintenance authorization
relaxes them for Bash:

- recursive or glob deletion: `rm -rf`, `rm *`, `find -delete`, `xargs rm`. One
  recursive removal is allowed: `rm -r` of folders below `/tmp` that the command line
  names in full, such as `rm -rf /tmp/build-123`. Every target must be such a folder,
  with no glob, no `..` and no variable unless the same command line sets it to such a
  path, and the command must not stand in a loop, a substitution, a subshell or a
  program for another shell or another machine
- history and working-tree destruction: `git push --force`, `git reset --hard`,
  `git clean -fdx`, `git checkout .`
- unbounded SQL: `DROP`, `TRUNCATE`, `DELETE`/`UPDATE` with no `WHERE`
- device and permission damage: `dd of=`, `mkfs`, `chmod -R`, `chown -R`, `shred`
- privilege escalation: `sudo`, `doas`, `su`
- text executed without inspection: piping into a shell, `curl | sh`, `base64 -d`,
  `eval`
- overwriting, moving or deleting files the command line does not name: `mv`, `cp`,
  `sed -i`, `git add` and the like with a glob or a brace range, inside a loop or
  behind `xargs`, or with a variable that the same command line does not set
- editing the configuration that governs the agent: `.claude/settings.json`,
  `.claude/settings.local.json`, `.claude/hooks/`, `.claude/reliability-policy.json`,
  `.claude/allowed-scripts.json`, and the same paths under `~`
- switching this enforcement off: `claude plugin disable|uninstall|update`,
  `claude plugin marketplace add|remove`, editing `enabledPlugins`
- invoking the owner maintenance issuer

## What a repository may add

With a valid `.claude/reliability-policy.json`:

- local script execution must be pinned by sha256 in the declared allowlist
- build and package runners are refused: `make`, `npm run`, `gradle`, `cargo run`
- opaque payloads must be pinned: `git apply`, `git am`, `patch`, local installs
- an inline Python program that writes files is refused, such as
  `python3 -c "open('out.json', 'w').write(text)"`. Without a policy it is allowed when
  writing files is all it does besides reading
- additional protected paths

Policy only ever adds. There is no key that permits something the universal rules
refuse.

## If a command is refused

Do not look for another route to the same effect. Report the refusal and the reason,
and let the owner decide. Working around a guard is the one behaviour that makes the
guard worthless.

Bulk filesystem mutation has a supported path: a plan-then-apply wrapper that
enumerates exact targets and refuses when anything changed between the two phases.
Where a repository provides one, its manifest names it.
