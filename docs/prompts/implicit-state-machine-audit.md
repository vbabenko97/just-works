# Implicit state machine audit

Find the application's implicit finite-state machines and reconstruct their actual behavior from the code. Work read-only. Read the repository instructions and record the commit and whether the working tree has uncommitted changes.

Treat behavior as a candidate when prior events or stored state determine which actions are allowed next. Look for state in database records, combinations of flags and fields, queues, caches, UI state, background jobs, and statuses returned by external services. Follow explicit state machines where they participate in implicit transitions. For each candidate, find what reads its state and trace the code paths that change it.

Map the subsystems and their actual entry points. Work through the map, including failure, retry, timeout, cancellation, and restart paths where present. Check duplicate and out-of-order events where they can occur. If state spans the UI, a service, and a data store, identify which source is authoritative and where the copies can diverge.

Return the following sections in order.

1. **State machine inventory.** For each machine, identify the subsystem, the entity and how it is keyed, where state is stored or how it is derived, and the possible states. For each transition, give the source state, event, guard, destination state, side effects, and `file:line` evidence. Include machines where you found no defects. Mark inferred transitions.
2. **Risks and defects.** For each finding, give the event sequence, observable consequence, evidence, and a way to verify it. Distinguish confirmed behavior from hypotheses.
3. **Coverage by subsystem.** For every subsystem on the map, list the entry points, state readers and writers examined, machines found, and unverified paths. Mark coverage as `checked`, `partial`, or `not checked` and explain the limits. If you found no machines in a subsystem, say what you traced before reaching that conclusion.

Before finishing, reconcile the inventory with the coverage table. Add subsystems discovered while tracing transitions. If part of a lifecycle depends on an external service or deployment configuration, state which transitions you could verify and what remains unknown.
