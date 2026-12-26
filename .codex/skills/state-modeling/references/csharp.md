# C# patterns

Check `TargetFramework` and `LangVersion` in the `.csproj` first, as csharp-coding requires. C# 15 on .NET 11 added closed hierarchies and union types, and with them compiler-checked coverage for states that carry data. Earlier versions need the fallback near the end. The examples implement one lifecycle, a background job, from the state table in [SKILL.md](../SKILL.md#state-table).

When the project already uses the Stateless library, configure the machine there, in the owning class, and skip the hand-written forms below.

## Make a missing state a build error

A switch expression with no discard arm warns when a case is missing. Promote that warning to an error, and silence the separate warning about numeric values that no enum member names:

```ini
[*.cs]
dotnet_diagnostic.CS8509.severity = error
dotnet_diagnostic.CS8524.severity = none
```

With these lines in `.editorconfig`, adding a state fails the build at every switch expression that has not handled it. This holds for enums and for closed hierarchies. An out-of-range enum value still throws `SwitchExpressionException` at run time. Do not add a `_ =>` arm that returns a default; it turns the check off for that switch.

## Status-only machine

Use this when no state carries data and no transition has a guard. It cannot identify an asynchronous attempt, so do not use it for work that crosses an `await`, persists, times out, or retries; use the state-carrying form below.

```csharp
public enum JobStatus { Queued, Running, Done, Failed, Cancelled }

public enum JobTrigger { Start, Succeed, Fail, TimeOut, Retry, Cancel }

public sealed class InvalidTransitionException(JobStatus status, JobTrigger trigger)
    : InvalidOperationException($"'{trigger}' is not allowed in '{status}'.")
{
    public JobStatus Status { get; } = status;
    public JobTrigger Trigger { get; } = trigger;
}

public static class JobLifecycle
{
    public static JobStatus Next(JobStatus status, JobTrigger trigger) => (status, trigger) switch
    {
        (JobStatus.Queued, JobTrigger.Start) => JobStatus.Running,
        (JobStatus.Running, JobTrigger.Succeed) => JobStatus.Done,
        (JobStatus.Running, JobTrigger.Fail or JobTrigger.TimeOut) => JobStatus.Failed,
        (JobStatus.Failed, JobTrigger.Retry) => JobStatus.Queued,
        // A duplicate delivery of the result is ignored by decision, not by accident.
        (JobStatus.Done, JobTrigger.Succeed) => JobStatus.Done,
        (JobStatus.Queued or JobStatus.Running or JobStatus.Failed, JobTrigger.Cancel)
            => JobStatus.Cancelled,
        _ => throw new InvalidTransitionException(status, trigger),
    };

    public static string Describe(JobStatus status) => status switch
    {
        JobStatus.Queued => "waiting for a worker",
        JobStatus.Running => "running",
        JobStatus.Done => "finished",
        JobStatus.Failed => "failed",
        JobStatus.Cancelled => "cancelled",
    };
}
```

`Next` keeps its discard arm, because the table rejects every pair it does not list. `Describe` has none, so the compiler checks it. The primary constructor needs C# 12; use an ordinary constructor on older targets.

## States that carry data: C# 15

A `closed` class can be derived only inside its own assembly, so the compiler knows the full list of states and a switch over it needs no discard arm.

```csharp
public closed record class Job
{
    public sealed record class Queued(int Attempt) : Job;
    public sealed record class Running(
        int Attempt, DateTimeOffset StartedAt, DateTimeOffset DeadlineAt) : Job;
    public sealed record class Done(int Attempt, Uri ResultUrl) : Job;
    public sealed record class Failed(string Error, int Attempt) : Job;
    public sealed record class Cancelled(DateTimeOffset CancelledAt) : Job;
}

public closed record class JobEvent
{
    public sealed record class Start(DateTimeOffset At, TimeSpan Timeout) : JobEvent;
    public sealed record class Succeed(int Attempt, Uri ResultUrl) : JobEvent;
    public sealed record class Fail(int Attempt, string Error) : JobEvent;
    public sealed record class TimeOut(int Attempt, DateTimeOffset At) : JobEvent;
    public sealed record class Retry : JobEvent;
    public sealed record class Cancel(DateTimeOffset At) : JobEvent;
}

public static class JobMachine
{
    public const int MaxAttempts = 3;

    public static Job Apply(Job job, JobEvent e) => (job, e) switch
    {
        (Job.Queued q, JobEvent.Start s)
            => new Job.Running(q.Attempt + 1, s.At, s.At + s.Timeout),
        (Job.Running r, JobEvent.Succeed s) when s.Attempt == r.Attempt
            => new Job.Done(r.Attempt, s.ResultUrl),
        (Job.Running r, JobEvent.Fail f) when f.Attempt == r.Attempt
            => new Job.Failed(f.Error, r.Attempt),
        (Job.Running r, JobEvent.TimeOut t)
            when t.Attempt == r.Attempt && t.At >= r.DeadlineAt
            => new Job.Failed("timed out", r.Attempt),
        (Job.Failed f, JobEvent.Retry) when f.Attempt < MaxAttempts
            => new Job.Queued(f.Attempt),
        (Job.Done d, JobEvent.Succeed s)
            when s.Attempt == d.Attempt && s.ResultUrl == d.ResultUrl => d,
        (Job.Queued or Job.Running or Job.Failed, JobEvent.Cancel c)
            => new Job.Cancelled(c.At),
        _ => throw new InvalidOperationException(
            $"{e.GetType().Name} is not allowed in {job.GetType().Name}."),
    };

    public static string Describe(Job job) => job switch
    {
        Job.Queued => "waiting for a worker",
        Job.Running r => $"running, attempt {r.Attempt}",
        Job.Done d => $"finished: {d.ResultUrl}",
        Job.Failed f => $"failed: {f.Error}",
        Job.Cancelled => "cancelled",
    };
}
```

`Apply` is pure: side effects happen in the caller, after the new state is stored. A `union` declaration gives the same coverage check when the state types share no base class.

## States that carry data: C# 14 and earlier

The compiler cannot prove an ordinary class hierarchy complete. Close it by hand with a private constructor and nested types, and send every branch on the state through one `Match` method. Adding a state changes the signature of `Match`, and each caller stops compiling until it handles the new state.

```csharp
public abstract record Job
{
    private Job() { }

    public sealed record Queued(int Attempt) : Job;
    public sealed record Running(
        int Attempt, DateTimeOffset StartedAt, DateTimeOffset DeadlineAt) : Job;
    public sealed record Done(int Attempt, Uri ResultUrl) : Job;
    public sealed record Failed(string Error, int Attempt) : Job;
    public sealed record Cancelled(DateTimeOffset CancelledAt) : Job;

    public T Match<T>(
        Func<Queued, T> queued,
        Func<Running, T> running,
        Func<Done, T> done,
        Func<Failed, T> failed,
        Func<Cancelled, T> cancelled) => this switch
    {
        Queued s => queued(s),
        Running s => running(s),
        Done s => done(s),
        Failed s => failed(s),
        Cancelled s => cancelled(s),
        _ => throw new System.Diagnostics.UnreachableException(),
    };
}

public static class JobText
{
    public static string Describe(Job job) => job.Match(
        queued: _ => "waiting for a worker",
        running: r => $"running, attempt {r.Attempt}",
        done: d => $"finished: {d.ResultUrl}",
        failed: f => $"failed: {f.Error}",
        cancelled: _ => "cancelled");
}
```

Write the transition function as in the C# 15 example; its discard arm stays. `UnreachableException` needs .NET 7 or later.

## Persistence

For a string column, EF Core can map an enum with `HasConversion<string>()`. Include the expected state and the claimed attempt in the predicate for success, failure and timeout. [ExecuteUpdateAsync](https://learn.microsoft.com/en-us/ef/core/saving/execute-insert-update-delete#concurrency-control-and-rows-affected) returns the number of affected rows. It cannot return the incremented attempt. For a PostgreSQL claim, use a parameterized `UPDATE … RETURNING attempt` as in [persistence.md](persistence.md). A separate read after committing could pick up a newer attempt.

## Tests

Test `Next` and `Apply` directly, with no mocks: one case per table row written by hand, one per guard (retry at the attempt limit, `TimeOut` before the deadline, a duplicate `Succeed` with a different result), stale success and failure after a retry, current success and failure, and one rejected pair. In xUnit, a `[Theory]` with one `[InlineData]` line per row keeps the table visible in the test file.
