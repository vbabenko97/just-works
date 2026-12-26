---
name: state-modeling
description: Apply when writing, changing, designing, or reviewing code in which something has a lifecycle, such as a job, order, payment, upload, session, connection, multi-step form, bot conversation, or agent loop, or anything with a status, phase, step, or retry count. Apply before adding a boolean, status string, or nullable timestamp to such an entity, when a spec or plan describes states or steps, and when asked to find implicit state machines, impossible states, stuck records, status-column sprawl, or a race on a status. Covers when a lifecycle needs an explicit state machine, the state table, one state field with per-state data, a single transition function, exhaustiveness checks, conditional writes, and an audit procedure, with patterns for Python, C#, and TypeScript. Not for parsers, lexers, or regex automata, React hook mechanics (react-coding), HTTP retry policies (python-coding), drawing a diagram only (plantuml-diagramming), or infrastructure state such as Terraform.
---

# State modeling

Project conventions override these defaults. Before writing, find how the project already models lifecycles (a state machine library, a status enum, a transition function) and extend that pattern instead of adding a second one.

Anything with a lifecycle is a state machine whether or not the code says so. The machine is implicit when the current phase lives in several fields (flags, status strings, nullable timestamps, a handle that is null while idle) and the transitions are spread across handlers. Those fields can then hold combinations nobody intended, and no single place says which event is legal in which phase. This skill keeps each machine in one named, readable place.

## When a lifecycle needs an explicit machine

Model it explicitly when either holds:

- it has more than two phases;
- a phase lasts across an `await`, a timer, a retry, a queue, a request boundary, or a handoff to another owner (module, service, worker, person).

Leave a two-phase flag alone when it has one owner, no asynchronous step, and no field combination that would be invalid, and say so in one line. `is_archived` on a record is a flag, not a machine.

Lifecycles usually hide in background jobs and queue items, orders and payments, uploads and exports, sessions and connections, multi-step forms, bot conversations, agent loops that wait on tools or approvals, and rollouts or migrations.

## Never rules

- **Never add a boolean, status string, or nullable timestamp that encodes a lifecycle another field already tracks.** Two sources of truth drift apart. Add a state or an event to the existing machine. A fact such as `paid_at` is fine when it belongs to one state and a constraint ties it to that state.
- **Never store what the state implies.** `is_finished` is a property computed from the state, not a column or an attribute.
- **Never assign the state field outside its owner.** Handlers send events to one transition function. A direct `job.status = "done"` skips every guard.
- **Never compare raw status strings outside the owning module.** Use the enum or union, so a renamed or added state breaks the build instead of leaving a branch that silently never matches.
- **Never read a shared state and write it in a separate step.** A database row, a cache entry, or an object used by several tasks can change in between. Use one conditional write and act on whether it applied.
- **Never continue after an `await` on a state you read before it.** The entity may have been cancelled, timed out, or retried while the code waited. Re-check through a conditional transition.
- **Never accept a callback from an old attempt.** A retry must issue a new monotonic attempt token, and every success, failure, and timeout from asynchronous work must condition its transition on that token.
- **Never leave a partial transition on an error path.** Code that writes the new state and then fails, or catches and logs after the write, strands the entity in a state it has not earned.
- **Never encode a required call order as a convention** (`init()` before `start()`). Make the order a state, or have the earlier step return the object the later step needs.
- **Never fold independent concerns into one machine.** Payment and delivery that change independently are two machines, not one machine with their product.
- **Never silently ignore an event the table does not list.** Reject it with an error that names the state and the event, unless the table says this pair is ignored.

## Workflow

1. **Name the lifecycle and its owner.** One module owns the state and the transition function; everything else requests transitions. Name the module after the lifecycle (`job_lifecycle.py`, `JobLifecycle.cs`) so a reader can find the machine by searching for the entity.
2. **Write the state table before code**, in the spec, the ticket, or a comment next to the transition function. Use the [format below](#state-table). When the table leaves a question open, ask; do not invent the answer.
3. **Encode it.** One field holds the state. Data that exists only in some states lives on those states. One function maps a state and an event to the next state and rejects every pair the table does not list. Patterns: [Python](references/python.md), [C#](references/csharp.md), [TypeScript](references/typescript.md).
4. **Make coverage a build error.** Wherever code branches on the state, use the language's exhaustiveness check, so adding a state breaks every branch that ignores it.
5. **Persist it honestly.** A phase that can outlive the process, such as a wait for a human approval, a webhook, or a long job, is stored, not held in memory. Use one status column with a constraint, make every transition a conditional write, and perform side effects after the write commits: [references/persistence.md](references/persistence.md).
6. **Test the table.** One hand-written test per row, one for a rejected pair, one per guard, and a structural check that every state is reachable and only terminal states have no exit.

## State table

States are adjectives or nouns for what is true now (`queued`, `running`). Events are verbs for what happened or was requested (`start`, `time_out`). Keep the table within one screen.

| State | Data it owns | Event | Guard | Next state |
|---|---|---|---|---|
| `queued` (initial) | `attempt` | `start` | atomically increment and return `attempt` | `running` |
| `running` | `attempt`, `started_at`, `deadline_at` | `succeed(attempt)` | event attempt equals current `attempt` | `done` |
| | | `fail(attempt)` | event attempt equals current `attempt` | `failed` |
| | | `time_out(attempt)` | event attempt equals current `attempt` and now ≥ `deadline_at` | `failed` |
| `failed` | `error`, `attempt` | `retry` | `attempt < max_attempts` | `queued` |
| `done` (terminal) | `result_url`, `attempt` | `succeed(attempt)` | same attempt and result | `done` (duplicate ignored) |
| `queued`, `running`, `failed` | | `cancel` | | `cancelled` |
| `cancelled` (terminal) | `cancelled_at` | | | |

Every pair not listed is rejected.

The table is complete when it answers these questions:

- Which state is initial, and which are terminal?
- What data exists only in one state?
- Which events can arrive twice, late, or out of order (retries, webhooks, double clicks), and is each case accepted, ignored, or rejected?
- Which token identifies the claimed attempt, where is it generated atomically, and which events must carry it? A stale attempt is rejected, even if a newer attempt is currently `running`.
- What do `cancel` and `time_out` do in every non-terminal state?
- If the process dies between the state write and its side effect, what does a restart find, and what does it do?
- Which module owns the state, and who may request a transition?

Draw the diagram from the table with the plantuml-diagramming skill when a reader needs one. The table stays the source of truth.

## Choosing the mechanism

| Situation | Mechanism |
|---|---|
| Flat machine that fits on one screen | Enum or tagged union, plus a transition table or function |
| The project already uses a state machine library (XState, `transitions`, Stateless) | That library, in its installed version and existing style |
| Nested states, entry and exit actions, many timers | A statechart library; do not hand-roll hierarchy |
| The lifecycle spans services, long waits, or human steps | A workflow engine the platform already runs (Step Functions, Temporal); the workflow definition is the machine |

Do not add a library or an engine for a machine a table can hold.

## Auditing existing code

When asked to find implicit state machines, to review a lifecycle, or to explain stuck or impossible records, follow [references/audit.md](references/audit.md). It holds the signals, the sweep procedure, the defect kinds, the ranking, the report format, and a short checklist for reviewing a diff. Report first; change code only when asked.

## Proportionality

Match the effort to the lifecycle. A four-state job needs a table in a comment, an enum, one function, and a handful of tests. It does not need a library, a diagram, or a design document. Name the flags you decided to leave alone and say why.

Sources and authorship: [SOURCES.md](SOURCES.md).
