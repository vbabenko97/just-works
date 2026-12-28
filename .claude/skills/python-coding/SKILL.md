---
name: python-coding
description: Apply when writing or editing Python (.py) files. Behavioral corrections for error handling, async patterns, resource management, data modeling, type safety, security defaults, and common antipatterns.
---

# Python Coding

Project conventions override these defaults. Read 2-3 nearby modules and `pyproject.toml` (Python target, linter, tooling) before writing.

## Never rules

- **Never `except: pass`**, and never a broad `except Exception` without re-raise or logging. Catch specific types; a broad catch makes a typo-induced `KeyError` look like a network failure.
- **Never use naive datetimes.** `datetime.now()` and `datetime.utcnow()` (deprecated since 3.12) return naive values. Use `datetime.now(tz=timezone.utc)`, and `zoneinfo.ZoneInfo` rather than `pytz` for other zones.
- **Never `random` for tokens, keys, or session IDs.** Use `secrets`.
- **Never `shell=True` when any argument can contain external input.** Pass an argument list.
- **Never trust external input in parsers or queries.** Parameterize SQL instead of formatting strings, use `yaml.safe_load`, never `pickle.load` untrusted data, and never `eval`/`exec` external input (`ast.literal_eval` for literals).
- **Never block the event loop in `async def`.** No `time.sleep()`, `requests`, or synchronous file I/O. Use `asyncio.sleep()`, `httpx`, or `asyncio.to_thread()`.

## Error handling

Re-raise at I/O boundaries with `raise ... from e` to keep the original traceback. Use `from None` only when the cause is irrelevant to the caller. Define custom exception types when callers must tell failure modes apart.

```python
try:
    result = await db.fetchrow("SELECT * FROM users WHERE id = $1", user_id)
except asyncpg.PostgresError as e:
    raise DatabaseError(f"Failed to query user {user_id}") from e
```

Log unexpected failures with a traceback using `logger.exception("API call failed")` inside the `except` block or `exc_info=True` at lower levels. For expected input errors, identify the rejected item and reason without logging sensitive data or a traceback for each row.

On Python 3.14+, `except TimeoutError, ConnectionError:` is valid. Keep the parentheses when binding the exception with `as` or supporting older Python versions.

## Resource cleanup

Manage clients, pools and files with a context manager or `finally`. Let the owner of a shared client or pool expose its lifetime through a context manager. Use one `async with` for a fixed set of async resources and `AsyncExitStack` when the set varies at runtime.

## Async patterns

Prefer `asyncio.TaskGroup` (3.11+) for tasks that should succeed together. An ordinary unhandled task exception cancels the remaining tasks. Handle grouped failures with `except*`. On 3.15+, use `tg.cancel()` to end the group early when its goal is met. Use `gather(return_exceptions=True)` when partial results matter and handle exceptions in the results.

Share one client with an explicit timeout across concurrent requests. Match the project's HTTP package throughout a call path. The examples use `httpx`. If the project uses `httpx2`, use its clients and exception types together, since the two packages define distinct classes.

```python
async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
    async with asyncio.TaskGroup() as tg:
        users = tg.create_task(client.get("/users"))
        orders = tg.create_task(client.get("/orders"))
```

## Type hints

- Use `object`, not `Any`, for "accepts anything". `Any` disables checking; reserve it for what the type system cannot express.
- Accept abstract types in parameters (`Sequence`, `Mapping`, `Iterable`) and return concrete ones (`list`, `dict`).
- Use `class Repository[T]` syntax when the project targets 3.12+, `TypeVar` otherwise.
- Python 3.14+ defers annotation evaluation by default. Forward references in annotations can usually be unquoted. Check when a framework resolves them before removing `from __future__ import annotations`, which stores annotations as strings.

## Data modeling

| Use case | Choice |
|----------|--------|
| API request/response, config from env or files | Pydantic (validation at the boundary) |
| Internal data transfer, value objects | dataclass; `frozen=True` for value objects, `slots=True` for many instances |
| Fixed value sets | `StrEnum` (`IntEnum` only for integer codes required by other systems) |

## Retries

Retry only transient failures (network errors, 429, 5xx) with tenacity; let other 4xx errors propagate. Pass the shared client into the retried function so each attempt reuses the connection pool.

```python
def _is_transient(e: BaseException) -> bool:
    if isinstance(e, httpx.HTTPStatusError):
        return e.response.status_code >= 500 or e.response.status_code == 429
    return isinstance(e, httpx.RequestError)

@retry(
    retry=retry_if_exception(_is_transient),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True,
)
async def fetch(client: httpx.AsyncClient, url: str) -> dict[str, Any]:
    response = await client.get(url)
    response.raise_for_status()
    return response.json()
```

## Imports and testing

- Use `pathlib.Path` over `os.path`. Keep imports free of side effects (no connections, file reads, or computation at module level).
- On Python 3.15+, consider a module-level `lazy import` for an expensive dependency used only on some paths. Keep imports eager if startup needs registration side effects or must surface an import failure immediately.
- Match the project's test runner and async plugin (`pytest-asyncio` with `asyncio_mode = "auto"` needs no `@pytest.mark.asyncio`; check for an `anyio` setup).
- A test may check for `None`, a side effect, or both. If it misses the regression it should catch, strengthen its setup or assertions within the task's scope. Report gaps in unrelated tests without rewriting or deleting them.
