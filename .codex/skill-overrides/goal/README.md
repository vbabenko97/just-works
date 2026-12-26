# Goal routing in Codex

Invoke `$goal` with the task and its acceptance criteria. The current session
coordinates the work using the [routing rules](SKILL.md).

The optional roles `goal-architect`, `goal-implementer` and `goal-security` come
from the active Codex environment. Check the available roles and their actual
configuration before planning a hand-off. A skills-only install leaves agents,
model choices and turn limits untouched.

Claude Code has a separate `/goal` implementation with an optional CLI bridge.
Codex uses its own delegation and review tools.
