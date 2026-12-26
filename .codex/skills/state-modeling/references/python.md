# Python patterns

Targets Python 3.11+ (`StrEnum`, `typing.assert_never`). On 3.10, use `class Status(str, Enum)` and `typing_extensions.assert_never`. The examples implement one lifecycle, a background job, from the state table in [SKILL.md](../SKILL.md#state-table).

Pick the smallest form that holds the table:

| The lifecycle has | Use |
|---|---|
| States only, no per-state data, no guards | [Status-only machine](#status-only-machine) |
| Data that exists only in some states, or guards | [States that carry data](#states-that-carry-data) |

Also here: [branching on the state](#branching-on-the-state), [parsing at the boundary](#at-the-boundary), [asynchronous handlers](#asynchronous-handlers), and [tests](#tests).

## Status-only machine

The table is data. A pair that is not in it is rejected. This form cannot identify an asynchronous attempt, so do not use it for work that crosses an `await`, persists, times out, or retries; use the state-carrying form below.

```python
from enum import StrEnum


class Status(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Event(StrEnum):
    START = "start"
    SUCCEED = "succeed"
    FAIL = "fail"
    TIME_OUT = "time_out"
    RETRY = "retry"
    CANCEL = "cancel"


TERMINAL = frozenset({Status.DONE, Status.CANCELLED})
CANCELLABLE = (Status.QUEUED, Status.RUNNING, Status.FAILED)

TRANSITIONS: dict[tuple[Status, Event], Status] = {
    (Status.QUEUED, Event.START): Status.RUNNING,
    (Status.RUNNING, Event.SUCCEED): Status.DONE,
    (Status.RUNNING, Event.FAIL): Status.FAILED,
    (Status.RUNNING, Event.TIME_OUT): Status.FAILED,
    (Status.FAILED, Event.RETRY): Status.QUEUED,
    # A duplicate delivery of the result is ignored by decision, not by accident.
    (Status.DONE, Event.SUCCEED): Status.DONE,
    **{(status, Event.CANCEL): Status.CANCELLED for status in CANCELLABLE},
}


class InvalidTransition(Exception):
    def __init__(self, status: Status, event: Event) -> None:
        super().__init__(f"{event.value!r} is not allowed in {status.value!r}")
        self.status = status
        self.event = event


def transition(status: Status, event: Event) -> Status:
    try:
        return TRANSITIONS[status, event]
    except KeyError:
        raise InvalidTransition(status, event) from None
```

Handlers call `transition`. Nothing else assigns a `Status`.

## States that carry data

Give each state its own frozen type holding only the data that exists in that state. A `Done` without a `result_url` cannot be constructed, and a guard such as the attempt limit sits next to the transition it protects.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta

MAX_ATTEMPTS = 3


@dataclass(frozen=True, slots=True)
class Queued:
    attempt: int = 0


@dataclass(frozen=True, slots=True)
class Running:
    attempt: int
    started_at: datetime
    deadline_at: datetime


@dataclass(frozen=True, slots=True)
class Done:
    attempt: int
    result_url: str


@dataclass(frozen=True, slots=True)
class Failed:
    error: str
    attempt: int


@dataclass(frozen=True, slots=True)
class Cancelled:
    cancelled_at: datetime


Job = Queued | Running | Done | Failed | Cancelled


@dataclass(frozen=True, slots=True)
class Start:
    at: datetime
    timeout: timedelta


@dataclass(frozen=True, slots=True)
class Succeed:
    attempt: int
    result_url: str


@dataclass(frozen=True, slots=True)
class Fail:
    attempt: int
    error: str


@dataclass(frozen=True, slots=True)
class TimeOut:
    at: datetime
    attempt: int


@dataclass(frozen=True, slots=True)
class Retry:
    pass


@dataclass(frozen=True, slots=True)
class Cancel:
    at: datetime


JobEvent = Start | Succeed | Fail | TimeOut | Retry | Cancel


class InvalidJobTransition(Exception):
    def __init__(self, job: Job, event: JobEvent) -> None:
        super().__init__(
            f"{type(event).__name__} is not allowed in {type(job).__name__}"
        )
        self.job = job
        self.event = event


def apply(job: Job, event: JobEvent) -> Job:
    match job, event:
        case Queued(attempt=n), Start(at=at, timeout=timeout):
            return Running(attempt=n + 1, started_at=at, deadline_at=at + timeout)
        case Running(attempt=n), Succeed(attempt=same, result_url=url) if same == n:
            return Done(attempt=n, result_url=url)
        case Running(attempt=n), Fail(attempt=same, error=error) if same == n:
            return Failed(error=error, attempt=n)
        case Running(attempt=n, deadline_at=due), TimeOut(at=at, attempt=same) if (
            same == n and at >= due
        ):
            return Failed(error="timed out", attempt=n)
        case Failed(attempt=n), Retry() if n < MAX_ATTEMPTS:
            return Queued(attempt=n)
        case Done(attempt=n, result_url=url), Succeed(
            attempt=same_attempt, result_url=same_url
        ) if same_attempt == n and same_url == url:
            return job  # duplicate delivery of the same result
        case Queued() | Running() | Failed(), Cancel(at=at):
            return Cancelled(cancelled_at=at)
        case _:
            raise InvalidJobTransition(job, event)
```

`apply` is pure: it takes a state and an event and returns a state. Side effects happen in the caller, after the new state is stored.

## Branching on the state

Code that behaves differently per state ends in `assert_never`. Under pyright or mypy, adding a state then fails the type check in every function that forgot it. `assert_never` also raises at run time, so the guard holds in a project with no type checker.

```python
from typing import assert_never


def describe(job: Job) -> str:
    match job:
        case Queued():
            return "waiting for a worker"
        case Running(attempt=n):
            return f"running, attempt {n}"
        case Done(result_url=url):
            return f"finished: {url}"
        case Failed(error=error):
            return f"failed: {error}"
        case Cancelled():
            return "cancelled"
        case _:
            assert_never(job)
```

The same ending works for `match status:` over a `StrEnum`. Do not write a `case _:` that returns a default; it hides the state someone adds next year.

## At the boundary

Stored rows and API payloads carry the state as a string. Parse them into the union once, at the boundary, with a pydantic discriminated union, so the rest of the code never inspects a `status` key on a dict.

```python
from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter


class QueuedRecord(BaseModel):
    status: Literal["queued"] = "queued"
    attempt: int = 0


class DoneRecord(BaseModel):
    status: Literal["done"] = "done"
    attempt: int
    result_url: str


JobRecord = Annotated[QueuedRecord | DoneRecord, Field(discriminator="status")]
job_record: TypeAdapter[QueuedRecord | DoneRecord] = TypeAdapter(JobRecord)
```

`job_record.validate_python({"status": "done"})` raises, because a finished job without a result is not a valid record. The remaining states follow the same shape.

## Asynchronous handlers

A handler never holds the state across an `await` and then writes it. It asks the store for a conditional transition and acts on the answer. The SQL behind such a store is in [persistence.md](persistence.md).

```python
import logging
from collections.abc import Awaitable, Callable
from typing import Protocol

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Claim:
    attempt: int


class JobStore(Protocol):
    """Each method performs one conditional write.

    claim atomically increments and returns the attempt. complete and fail accept only
    that attempt, so a worker from before a timeout and retry cannot finish a newer run.
    """

    async def claim(self, job_id: str) -> Claim | None: ...
    async def complete(self, job_id: str, attempt: int, result_url: str) -> bool: ...
    async def fail(self, job_id: str, attempt: int, error: str) -> bool: ...


async def run_job(
    job_id: str, store: JobStore, generate: Callable[[], Awaitable[str]]
) -> None:
    claim = await store.claim(job_id)
    if claim is None:
        return  # another worker took it, or it was cancelled before it started
    try:
        result_url = await generate()
    except Exception as e:
        if not await store.fail(job_id, claim.attempt, repr(e)):
            logger.info("job %s left attempt %s during generation", job_id, claim.attempt)
        raise
    if not await store.complete(job_id, claim.attempt, result_url):
        # Cancelled, timed out, or retried during generation: drop the stale result.
        logger.info("job %s left attempt %s during generation", job_id, claim.attempt)
```

## Tests

Write the row tests by hand from the spec table. Tests generated from `TRANSITIONS` only restate it and cannot catch a wrong table. Add one test per guard and one structural check.

```python
import pytest
from datetime import datetime, timedelta, timezone


def test_start_moves_a_queued_job_to_running() -> None:
    assert transition(Status.QUEUED, Event.START) is Status.RUNNING


def test_a_finished_job_cannot_be_started() -> None:
    with pytest.raises(InvalidTransition):
        transition(Status.DONE, Event.START)


def test_retry_is_rejected_after_the_last_attempt() -> None:
    exhausted = Failed(error="boom", attempt=MAX_ATTEMPTS)
    with pytest.raises(InvalidJobTransition):
        apply(exhausted, Retry())


def test_stale_success_and_failure_cannot_finish_a_retried_job() -> None:
    at = datetime.now(timezone.utc)
    first = apply(Queued(), Start(at=at, timeout=timedelta(minutes=1)))
    assert isinstance(first, Running)
    retried = apply(
        apply(first, TimeOut(at=first.deadline_at, attempt=first.attempt)), Retry()
    )
    second = apply(retried, Start(at=first.deadline_at, timeout=timedelta(minutes=1)))
    assert isinstance(second, Running)
    stale_events = (
        Succeed(attempt=first.attempt, result_url="old"),
        Fail(attempt=first.attempt, error="old"),
        TimeOut(at=second.deadline_at, attempt=first.attempt),
    )
    for event in stale_events:
        with pytest.raises(InvalidJobTransition):
            apply(second, event)
    completed = apply(second, Succeed(attempt=second.attempt, result_url="new"))
    assert isinstance(completed, Done)
    timed_out = apply(second, TimeOut(at=second.deadline_at, attempt=second.attempt))
    assert isinstance(timed_out, Failed)
    assert isinstance(apply(second, Fail(attempt=second.attempt, error="new")), Failed)


def test_every_state_is_reachable_and_only_terminal_states_have_no_exit() -> None:
    reachable = {Status.QUEUED}
    frontier = [Status.QUEUED]
    while frontier:
        current = frontier.pop()
        for (source, _), target in TRANSITIONS.items():
            if source is current and target not in reachable:
                reachable.add(target)
                frontier.append(target)
    assert reachable == set(Status)

    has_exit = {
        source for (source, _), target in TRANSITIONS.items() if target is not source
    }
    assert set(Status) - has_exit == TERMINAL
```

For a machine with concurrency or persistence, add a Hypothesis `RuleBasedStateMachine` that fires random events and asserts the invariants after each step.
