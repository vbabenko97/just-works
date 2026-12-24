# Full repository audit

Audit the repository in its current state and recommend the highest-impact improvements. Work read-only. Start by reading the repository instructions. Record the commit and whether the working tree has uncommitted changes.

Build a subsystem map from the actual entry points and configuration. Include user-facing flows, APIs, background jobs, data stores, external integrations, tests, and build and deployment paths where present. Use existing documentation to identify requirements and compare them with the implementation.

Work through the map. For each subsystem, trace the main scenarios from their entry points to an observable result or data change. Check significant failure and recovery paths. State any findings that depend on particular configuration, data versions, or external services. Use safe local checks when they can resolve a material uncertainty without changing repository files or external state. For scenarios that require outside access or a write, describe the verification still needed.

Return the following sections in order.

1. **Verdict.** Summarize where the most consequential problems are and what to address first.
2. **Prioritized findings.** For each finding, give the subsystem, `file:line` evidence, the concrete scenario, the impact, the smallest effective change, and how to verify it. Say whether the finding is supported by code inspection, confirmed by a local check, or still a hypothesis.
3. **Coverage by subsystem.** For every subsystem on the map, list its entry points, the scenarios traced, a coverage status of `checked`, `partial`, or `not checked`, and any limits. Include subsystems where you found no significant problems. Mark a subsystem `checked` only when you traced its main scenarios and significant failure paths within the audit scope.

Before finishing, reconcile the coverage table against the initial map. Add subsystems discovered during the audit and record their actual coverage. State which conclusions could change after checking the uncovered areas.
