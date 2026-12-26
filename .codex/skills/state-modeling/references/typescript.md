# TypeScript patterns

Follows typescript-coding: unions instead of `enum`, a `never` check at the end of every `switch` over a union, no `any`. The examples implement one lifecycle, a background job, from the state table in [SKILL.md](../SKILL.md#state-table).

When the project already depends on XState, write the lifecycle as a machine in the installed major version, next to the existing machines, and skip the hand-written forms below. Do not introduce XState for a machine that one screen of code can hold.

## States that carry data

A discriminated union gives each state its own shape, so a finished job without a `resultUrl` does not type-check. Events get the same treatment.

```typescript
export type Job =
  | { readonly status: 'queued'; readonly attempt: number }
  | {
      readonly status: 'running';
      readonly attempt: number;
      readonly startedAt: Date;
      readonly deadlineAt: Date;
    }
  | {
      readonly status: 'done';
      readonly attempt: number;
      readonly resultUrl: string;
    }
  | {
      readonly status: 'failed';
      readonly error: string;
      readonly attempt: number;
    }
  | { readonly status: 'cancelled'; readonly cancelledAt: Date };

export type JobEvent =
  | { readonly type: 'start'; readonly at: Date; readonly timeoutMs: number }
  | { readonly type: 'succeed'; readonly attempt: number; readonly resultUrl: string }
  | { readonly type: 'fail'; readonly attempt: number; readonly error: string }
  | { readonly type: 'timeOut'; readonly attempt: number; readonly at: Date }
  | { readonly type: 'retry' }
  | { readonly type: 'cancel'; readonly at: Date };
```

## The transition function

One function owns every transition. It is pure, each `case` mirrors the rows of one state in the table, and a pair the table does not list falls through to the error at the end.

```typescript
export const MAX_ATTEMPTS = 3;

export class InvalidTransitionError extends Error {
  readonly status: Job['status'];
  readonly eventType: JobEvent['type'];

  constructor(status: Job['status'], eventType: JobEvent['type']) {
    super(`'${eventType}' is not allowed in '${status}'`);
    this.name = 'InvalidTransitionError';
    this.status = status;
    this.eventType = eventType;
  }
}

export function transition(job: Job, event: JobEvent): Job {
  switch (job.status) {
    case 'queued':
      if (event.type === 'start') {
        return {
          status: 'running',
          attempt: job.attempt + 1,
          startedAt: event.at,
          deadlineAt: new Date(event.at.getTime() + event.timeoutMs),
        };
      }
      if (event.type === 'cancel') {
        return { status: 'cancelled', cancelledAt: event.at };
      }
      break;
    case 'running':
      if (event.type === 'succeed' && event.attempt === job.attempt) {
        return { status: 'done', attempt: job.attempt, resultUrl: event.resultUrl };
      }
      if (event.type === 'fail' && event.attempt === job.attempt) {
        return { status: 'failed', error: event.error, attempt: job.attempt };
      }
      if (
        event.type === 'timeOut' &&
        event.attempt === job.attempt &&
        event.at.getTime() >= job.deadlineAt.getTime()
      ) {
        return { status: 'failed', error: 'timed out', attempt: job.attempt };
      }
      if (event.type === 'cancel') {
        return { status: 'cancelled', cancelledAt: event.at };
      }
      break;
    case 'failed':
      if (event.type === 'retry' && job.attempt < MAX_ATTEMPTS) {
        return { status: 'queued', attempt: job.attempt };
      }
      if (event.type === 'cancel') {
        return { status: 'cancelled', cancelledAt: event.at };
      }
      break;
    case 'done':
      if (
        event.type === 'succeed' &&
        event.attempt === job.attempt &&
        event.resultUrl === job.resultUrl
      ) {
        return job; // duplicate delivery of the same result
      }
      break;
    case 'cancelled':
      break;
    default: {
      const _exhaustive: never = job;
      return _exhaustive;
    }
  }
  throw new InvalidTransitionError(job.status, event.type);
}
```

`cancel` is written out in each state that accepts it. A shared "anything that is not terminal" shortcut would make the next new state cancellable without anyone deciding so.

## Branching on the state

Every `switch` over the state ends in the `never` check. Adding a state to `Job` then fails compilation in each function that has not handled it.

```typescript
export function describe(job: Job): string {
  switch (job.status) {
    case 'queued':
      return 'waiting for a worker';
    case 'running':
      return `running, attempt ${job.attempt}`;
    case 'done':
      return `finished: ${job.resultUrl}`;
    case 'failed':
      return `failed: ${job.error}`;
    case 'cancelled':
      return 'cancelled';
    default: {
      const _exhaustive: never = job;
      return _exhaustive;
    }
  }
}
```

## Status-only table

When no state carries data and no transition has a guard, the table can be an object. It cannot identify an asynchronous attempt, so do not use it for work that crosses an `await`, persists, times out, or retries. `satisfies` turns a missing row or a misspelled target into a compile error, while `as const` keeps the literal types.

```typescript
export type Status = Job['status'];
export type EventType = JobEvent['type'];

const TRANSITIONS = {
  queued: { start: 'running', cancel: 'cancelled' },
  running: {
    succeed: 'done',
    fail: 'failed',
    timeOut: 'failed',
    cancel: 'cancelled',
  },
  failed: { retry: 'queued', cancel: 'cancelled' },
  done: { succeed: 'done' },
  cancelled: {},
} as const satisfies Record<Status, Partial<Record<EventType, Status>>>;

export function nextStatus(status: Status, event: EventType): Status {
  const row: Partial<Record<EventType, Status>> = TRANSITIONS[status];
  const next = row[event];
  if (next === undefined) {
    throw new InvalidTransitionError(status, event);
  }
  return next;
}
```

## In React

Three `useState` flags (`isLoading`, `error`, `data`) are the usual implicit machine: eight combinations, of which four are normally meant. Hold the union in one `useReducer(transition, initial)` and render from a `switch` on its `status`. Hook mechanics belong to react-coding.

## Tests

Test `transition` directly, with no mocks: one case per table row written by hand, one per guard (retry at the attempt limit, `timeOut` before the deadline, a duplicate `succeed` with a different result), stale success and failure after a retry, current success and failure, and one rejected pair that asserts `InvalidTransitionError`.
