# Auditing code for implicit state machines

Use this for "find the implicit state machines", for a lifecycle review, for a bug report about stuck or impossible records, and for a diff that touches a lifecycle. The audit is read-only. Change code only when the user asks, and then follow the workflow in [SKILL.md](../SKILL.md).

## What counts

An implicit state machine is behavior whose current phase, and with it the set of events that are legal next, is spread over several fields or over the order of calls. One boolean can be enough. A group of flags is not automatically one machine. The test is whether the outcome of a valid event depends on a remembered phase.

## Signals

In code:

- two or more booleans on one object or component (`is_loading`, `has_error`, `is_done`);
- a status string or an integer step compared in several modules;
- nullable timestamps that record progress (`paid_at`, `shipped_at`, `cancelled_at`);
- a handle that is null while idle (a task, timer, connection, lock, or subscription);
- sentinel values that separate "not started" from "started and empty" (`None` against `[]`, `-1`, `""`);
- collections of ids named for a phase (`pending`, `in_flight`, `deleting`);
- counters that stand for a phase (a retry count, a step index, a generation or epoch number);
- a worker claim, lease, generation, or attempt token that is not returned atomically or is missing from late callback writes;
- fields that are always written together, or a getter that folds several fields into one answer;
- methods that must be called in a fixed order;
- an `await`, a callback, or a timer between a check of the phase and the write that depends on it;
- an error handler that logs or returns a default after the phase was already written;
- paired operations on different paths (acquire and release, subscribe and unsubscribe);
- the same phase derived in two places from different fields.

In data:

- a status column next to flags or nullable timestamps that restate it;
- rows that sit in an intermediate status far longer than the process takes;
- flag combinations the code was never meant to produce. With read access to the data, count them using the combinations query in [persistence.md](persistence.md#moving-from-flags-to-one-column).

## Procedure

1. **Bound the search.** Name the repository, the product surface, and the entry points in scope. Record the commit and whether the working tree has uncommitted changes. Exclude generated and vendored code.
2. **Inventory before reading deeply.** For a whole-repository request, list the source areas with rough file counts, then sweep each area in turn. A single pass tends to stop after the first handful of candidates, however large the code base is, so without the inventory most of it goes unread. Sibling implementations, such as one class per provider, are inspected one by one.
3. **Reconstruct each candidate.** Name the entity and its owner. List the states as field combinations, the events, and the transitions, each with `path:line` evidence. Include the failure, retry, timeout, cancellation, and restart paths, and duplicate or out-of-order events where they can occur. When state spans the UI, a service, and a data store, say which copy is authoritative and where the copies can diverge. Mark what you inferred instead of read.
4. **Look for defects** from the table below. A defect needs a named state and an event or a sequence that reaches it.
5. **Rank and triage** every candidate. Drop none silently.
6. **Report** in the format below, and end with the coverage table. Before finishing, reconcile the candidates with the table and add the areas discovered while tracing transitions.

## Defect kinds

| Defect | What to look for |
|---|---|
| Impossible combination | A reachable sequence leaves the fields in a combination nobody meant, such as loading and error both set after a retry |
| Stuck state | A non-terminal state with no exit on some path: no timeout, or a crash after the write leaves the entity there |
| Unhandled event | A valid event arrives in a state that has no branch for it and is dropped or half-applied |
| Race | The phase is checked and written in separate steps, and two actors can interleave |
| Stale continuation | Work that finishes after the phase moved on writes its result anyway, such as a late response after cancel or a callback from attempt 1 after attempt 2 is running; inspect whether its conditional write includes the attempt, lease, or generation that claimed the work |
| Partial transition | Several fields change in separate writes, and an error between them leaves the entity half-moved |
| Divergent copies | Two modules compute the phase differently and can disagree |
| Leak | A paired operation is not undone on every exit from the state that started it |
| Mode blindness | A handler ignores a mode (read-only, offline, editing) that changes what the event should do |
| Dead state | A state or branch that nothing reaches; remove it, or find the missing transition |

## Ranking and triage

Rank by consequence first (lost or corrupted data, a duplicated side effect, a user who cannot proceed, a leak). Then rank by asynchronous exposure (awaits, timers, retries, several writers), then by how many modules read or write the fields, then by how many fields fold into the lifecycle. A cluster that scores high ranks high even when no failing path was traced; state the suspected conflict as a question.

Give each candidate one verdict:

- **Fix now**: a defect with a real consequence and a reachable path.
- **Ticket**: implicit and risky, but no traced defect, or the change is large.
- **Leave**: two phases, one owner, no asynchronous step, no invalid combination. Say why in one line.

## Report format

One section per candidate, in rank order, then the coverage table.

```markdown
## <Entity> lifecycle (owner: <module>)

Verdict: Fix now | Ticket | Leave. Rank <n> of <total>.

Fields that encode the phase: `<field>` (`path:line`), ...

| From | Event | To | Evidence |
|---|---|---|---|
| queued | start | running | `worker.py:41` |
| running | succeed | done | inferred from `handlers.py:88` |

Defects:
1. <kind>: in <state>, <event or sequence> leads to <consequence> (`path:line`).

Open questions: <pairs the code does not decide>.

Explicit form: <the states, where the transition function would live, what changes in storage>.
```

Close the report with a coverage table, one row per source area from the inventory. For example:

```markdown
| Area | Entry points, state readers and writers examined | Machines found | Coverage | Limits |
|---|---|---|---|---|
| `billing/` | `webhooks.py`, `invoices.py` | Invoice lifecycle | checked | |
| `workers/` | `render.py` | Job lifecycle | partial | the retry path depends on queue configuration that is not in the repository |
| `admin/` | | | not checked | outside the requested scope |
```

Coverage is `checked`, `partial`, or `not checked`. For an area with no machines, say what was traced before reaching that conclusion. When part of a lifecycle depends on an external service or on deployment configuration, say which transitions were verified and what remains unknown.

For an audit of one file or module, one line replaces the table: `Not examined: <what and why>`, or `Not examined: nothing in scope was skipped`.

## Reviewing a diff

Check what the diff touches. List an older problem in the same lines separately, marked as pre-existing.

- Does it add a boolean, a status value, or a nullable timestamp to an entity that already has a lifecycle?
- Does it add a state or an event without updating the table, every branch on the state, the column constraint, and the tests?
- Does it write the state field outside the owning module, or compare raw status strings there?
- Does it put an `await`, a timer, or a retry between a check of the state and the write that depends on it?
- Does an atomic claim return a monotonic attempt, lease, or generation token, and do all late success, failure, and timeout writes check it as well as the expected state?
- Does an error path leave the state written and the work undone, or the work done and the state unwritten?
- Does a new non-terminal state have a way out on every path, including timeout and cancel?
