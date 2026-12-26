# Persistence and concurrency

The examples use PostgreSQL and the job lifecycle from the state table in [SKILL.md](../SKILL.md#state-table). On another engine keep the shape (one conditional statement, then check the affected-row count) and take the syntax from sql-assistant.

## One column holds the state

```sql
CREATE TABLE jobs (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    status       text NOT NULL DEFAULT 'queued'
                 CHECK (status IN ('queued', 'running', 'done', 'failed', 'cancelled')),
    attempt      integer NOT NULL DEFAULT 0,
    started_at   timestamptz,
    deadline_at  timestamptz,
    result_url   text,
    error        text,
    cancelled_at timestamptz,
    created_at   timestamptz NOT NULL DEFAULT now(),
    CHECK ((status = 'running') = (deadline_at IS NOT NULL)),
    CHECK ((status = 'done') = (result_url IS NOT NULL)),
    CHECK ((status = 'failed') = (error IS NOT NULL)),
    CHECK ((status = 'cancelled') = (cancelled_at IS NOT NULL))
);
```

- The `status` check lists the states. Prefer a text column with a check, because changing the list is then an ordinary constraint change. Keep native enum types where the project already uses them.
- The other checks tie each piece of per-state data to its state, so a row cannot hold a combination the table does not allow. They also force each transition to clear the data of the state it leaves.
- Do not add a second column that restates the state (`is_done`, `processing`). Derive it in a query or a view.

## Every transition is one conditional write

Put the expected state in the `WHERE` clause and read the affected-row count. One row means the transition applied. Zero rows means the entity was not in the expected state: stop, and do not overwrite. A claim increments `attempt` and returns it; a worker carries that value through every asynchronous callback. Success, failure, and timeout check both `status` and `attempt`, so a late worker cannot finish a newer retry.

```sql
-- start: queued -> running
UPDATE jobs
   SET status = 'running', attempt = attempt + 1,
       started_at = now(), deadline_at = now() + interval '10 minutes'
 WHERE id = $1 AND status = 'queued'
 RETURNING attempt;

-- succeed: running -> done; $3 is the attempt returned by start
UPDATE jobs
   SET status = 'done', result_url = $2, deadline_at = NULL
 WHERE id = $1 AND status = 'running' AND attempt = $3;

-- fail: running -> failed; $3 is the attempt returned by start
UPDATE jobs
   SET status = 'failed', error = $2, deadline_at = NULL
 WHERE id = $1 AND status = 'running' AND attempt = $3;

-- retry: failed -> queued, guarded by the attempt limit
UPDATE jobs
   SET status = 'queued', error = NULL
 WHERE id = $1 AND status = 'failed' AND attempt < $2;

-- cancel: queued, running, or failed -> cancelled
UPDATE jobs
   SET status = 'cancelled', cancelled_at = now(), deadline_at = NULL, error = NULL
 WHERE id = $1 AND status IN ('queued', 'running', 'failed');
```

This is what makes two workers safe. When both send `start` for the same job, the second statement waits for the first to commit, re-checks its `WHERE` clause against the new row, and updates nothing. A timeout, retry, and second start give the new worker a larger attempt; a callback from the old attempt updates zero rows even though the job is again `running`. That is the behavior at PostgreSQL's default isolation level, read committed. At repeatable read or serializable the second statement fails with a serialization error instead; retry the transaction, and the retry updates nothing.

The pattern to remove is read, decide in application code, then write by `id` alone. Between the read and the write another request can move the entity, and the write then overwrites a state it never saw. When a transition must read other columns to compute the new state, do it in one transaction with `SELECT ... FOR UPDATE`, or keep a `version` column and include it in the `WHERE` clause.

## Claiming queued work

A worker that takes "the next job" claims it and moves it in one statement. `SKIP LOCKED` lets concurrent workers pass over a row another worker is claiming instead of waiting for it.

```sql
-- claim_next: the oldest queued job -> running
UPDATE jobs
   SET status = 'running', attempt = attempt + 1,
       started_at = now(), deadline_at = now() + interval '10 minutes'
 WHERE id = (
        SELECT id
          FROM jobs
         WHERE status = 'queued'
         ORDER BY created_at
         FOR UPDATE SKIP LOCKED
         LIMIT 1)
RETURNING id, attempt;
```

## Timeouts are events from a sweeper

Store the deadline in the row and let a scheduled job send `time_out`. A timer that lives only in a process is lost when that process restarts, and the entity then stays in `running` forever.

```sql
-- time_out: a delayed timer is specific to the attempt that scheduled it
UPDATE jobs
   SET status = 'failed', error = 'timed out', deadline_at = NULL
 WHERE id = $1 AND status = 'running' AND attempt = $2 AND deadline_at <= now();

-- Alternatively, a sweeper expires current rows atomically without enqueuing timers.
UPDATE jobs
   SET status = 'failed', error = 'timed out', deadline_at = NULL
 WHERE status = 'running' AND deadline_at <= now()
RETURNING id, attempt;
```

The sweeper checks the current deadline in the same statement that changes the row. If it sends events for later delivery instead, include the observed attempt in each event and use the first update. Give every waiting state a deadline or a way to detect stuck work.

## Side effects come after the commit

Keep the transition function pure and perform side effects (email, charge, webhook, enqueue) after the state write commits. A crash between the write and the effect will happen, so decide per effect which of these holds:

- the effect is idempotent, keyed on the entity, event and attempt when it can repeat, and a restart replays it, or
- the effect is recorded in an outbox row written in the same transaction as the state change, and a separate process delivers it.

Performing the effect first and writing the state second is how a customer gets two emails or two charges.

When another system owns the state (a payment provider, a delivery service), treat its webhooks as events into your machine and decide what a duplicate or out-of-order delivery does. Do not infer its state from your own flags.

## Transition log

When the history matters (audit, debugging stuck records, metrics per state), write a log row in the same statement as the state change.

```sql
CREATE TABLE job_transitions (
    job_id      uuid NOT NULL REFERENCES jobs (id),
    from_status text NOT NULL,
    event       text NOT NULL,
    to_status   text NOT NULL,
    at          timestamptz NOT NULL DEFAULT now()
);
```

```sql
-- succeed_logged: running -> done, with a log row
WITH moved AS (
    UPDATE jobs
       SET status = 'done', result_url = $2, deadline_at = NULL
     WHERE id = $1 AND status = 'running' AND attempt = $3
 RETURNING id
)
INSERT INTO job_transitions (job_id, from_status, event, to_status)
SELECT id, 'running', 'succeed', 'done' FROM moved;
```

The insert reports one row when the transition applied and none when it did not.

## Moving from flags to one column

1. Count the combinations that exist before deciding anything. Production data usually holds combinations the code was never meant to produce.

   ```sql
   -- combinations: which flag combinations exist, and how often
   SELECT is_running, is_failed,
          result_url IS NOT NULL AS has_result,
          error IS NOT NULL AS has_error,
          count(*)
     FROM legacy_jobs
    GROUP BY 1, 2, 3, 4
    ORDER BY count(*) DESC;
   ```

2. Map each observed combination to a state by decision. Send combinations the state table does not allow to a review list instead of a default state.
3. Add the status column, backfill it from the mapping, then add the checks.
4. Move the writers to the transition function, then the readers to the status column, then drop the flags. Until the flags are gone, nothing new may read them.
