# Owner procedure: updating the enforcement plugin

A Claude session cannot update, disable or uninstall this plugin. That is deliberate:
`enabledPlugins` lives in `~/.claude/settings.json`, which is protected from Write and
Edit, and the CLI routes that reach it without naming the file — `claude plugin
disable`, `uninstall`, `update`, `install`, `marketplace add|remove`, and `claude
config set` touching those keys — are denied universally. Verified by
`test_monotonic`, 9 self-protection commands × 3 policy states.

So the sequence below is yours, in your own terminal, with no agent involved.

## Check the working tree

Run `python3 tests/run_checks.py` from the repository root in your terminal before publishing an update. This checks the source, including protected paths in a Codex patch, with disposable fixtures. It leaves the installed plugin and hook trust unchanged. Update the marketplace only once the intended revision is available on its remote.

## Update

```
cd /Users/vitaliibabenko/babenko-dev/just-works
git pull
claude plugin marketplace update just-works
claude plugin update reliability@just-works
```

The marketplace refresh is required: it is a git clone of the remote, and
`plugin update` compares against what that clone contains.

The plugin declares no version, so each commit is a distinct installable revision and
the update reports the SHA it moved to:

```
✔ Plugin "reliability" updated from 8dcc512e4a4d to 363531892137 for scope user.
  Restart to apply changes.
```

`claude plugin update reliability` without the marketplace suffix fails with *"Plugin
not found"*. Use the qualified id.

## Codex: trust the hooks again

Codex installs the same plugin from the `just-works` marketplace into its own cache and
refreshes it without a command from you. After an update that changes a file under
`plugins/reliability/`, run `/hooks` in the Codex CLI, or open **Review hooks** or
**Settings > Hooks** in the desktop app, and trust the four `reliability@just-works`
hooks.

Codex binds trust to the hook and its bundled scripts. Review the changed code before approving it in [the hooks interface](https://developers.openai.com/codex/hooks/). In Codex 0.180.0 a changed fail-closed hook can stop every tool before the guard runs.

Check the blocked `preToolUse` event in the provider log. An error entry reading `plugin contents changed; hook approval required` identifies stale trust. In T3 Code, the relevant logs are under `~/.t3/userdata/logs/provider/`. A decision beginning with `[reliability/universal]` or `[reliability/policy]` means the guard ran and refused that operation. The generic `PreToolUse hook failed` message alone does not distinguish a trust problem from a launcher or runtime failure. If approval is current, check the event's error entries, command path, interpreter and timeout.

## Verify the installed SHA

```
python3 -c "import json,os;e=json.load(open(os.path.expanduser('~/.claude/plugins/installed_plugins.json')))['plugins']['reliability@just-works'][0];print(e['version'], e['gitCommitSha'], e['installPath'])"
git rev-parse HEAD
```

The recorded `gitCommitSha` must equal the commit you intended to install. The
`installPath` must be under `~/.claude/plugins/cache/`, which is what guarantees the
working tree is not what executes.

## Reload

Sessions that are already running pick up the new revision on their next hook call;
no restart is needed. Observed 2026-10-06: two sessions opened before the update, one
of them before three successive updates, both executed the newly installed revision
from `~/.claude/plugins/cache/` on their next Bash call. An update therefore reaches
work in progress too.

The session's start time does not tell you which revision it runs; the trace does.
After any Bash call in that session:

```
tail -1 ~/.claude/reliability-trace.jsonl | python3 -m json.tool | grep -E 'session_id|revision|cache_location|under_cache'
```

If `revision` still shows the old SHA, start a new session:

```
# in any running session
/exit
claude
```

## Post-update smoke test

Run this from the checkout matching the intended release, in your own terminal. It compares the installed Claude plugin with the checkout and exercises the configured commands using disposable fixtures.

```
python3 plugins/reliability/tests/test_manifest_cache_parity.py --require-current
```

For each client, make a harmless `pwd` call in a fresh session. Find that session's trace row and check the executing path.

```
tail -1 ~/.claude/reliability-trace.jsonl | python3 -m json.tool | grep -E 'session_id|cache_location|under_cache|revision|executing_file'
```

`under_cache` should be true and `cache_location` should name the client (`claude` or `codex`). A checkout reports false and null. `revision` is the package version or directory name. `revision_is_git_oid` reports whether it has the form of a full Git object ID. A short SHA or `local` does not identify the installed contents by itself. For the default Codex `local` directory, compare the whole tree with the release checkout.

```
python3 scripts/verify/verify_tree_equivalence.py plugins/reliability ~/.codex/plugins/cache/just-works/reliability/local --exclude __pycache__
```

Use the directory from the trace if your cache lives elsewhere. If a check fails, verify trust and the installed copy before deciding whether to roll back.

## Rollback to the previous known-good commit

The plugin manager installs from the marketplace clone, so rollback is a git operation
on the source plus a reinstall:

```
cd /Users/vitaliibabenko/babenko-dev/just-works
git log --oneline -5 -- plugins/reliability
git revert --no-edit <bad-commit>
git push origin main
claude plugin marketplace update just-works
claude plugin update reliability@just-works
```

Reverting forward is preferred over rewriting history, because the installed revision
is recorded as a SHA and a rewritten history leaves that record pointing at a commit
that no longer exists.

If the plugin is actively blocking work and you need it off immediately:

```
claude plugin disable reliability@just-works
```

Then start a fresh session. This removes the plugin's enforcement from Claude Code. The repository has no second copy of the enforcement hooks to take over. Codex manages its installation separately.

To remove it entirely:

```
claude plugin uninstall reliability@just-works
claude plugin marketplace remove just-works
```

Both leave `~/.claude/settings.json` otherwise untouched: the only keys involved are
`enabledPlugins` and `extraKnownMarketplaces`.
