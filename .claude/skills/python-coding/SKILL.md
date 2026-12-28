---
name: python-coding
description: Apply when writing or editing Python (.py) files. Behavioral corrections for error handling, async patterns, resource management, data modeling, type safety, security defaults, and common antipatterns.
---

# Python Coding

Follow project conventions. Read the affected code and check `pyproject.toml` or equivalent for the Python target and tooling.

## Safe defaults

- Use aware datetimes for instants (`datetime.now(timezone.utc)`) and `zoneinfo.ZoneInfo` for local time.
- Generate tokens, keys and session IDs with `secrets`.
- Pass subprocess arguments as a list with `shell=False`. Parameterize SQL.
- Use `yaml.safe_load`. Never unpickle untrusted data or run external input through `eval` or `exec`. Reserve `ast.literal_eval` for bounded, trusted literals.

## Error handling

- Catch specific exceptions around the failing call. Never silently swallow failures. A broad `except Exception` must re-raise or log.
- When translating I/O errors, add context and chain the cause with `raise ... from exc`. Reserve `from None` for irrelevant causes. Use distinct exception types for failures callers handle differently.
- Log unexpected failures with a traceback (`logger.exception(...)` in the handler or `exc_info=True`). For expected rejections, log only a safe identifier and reason. Keep secrets out of logs.
- Keep parentheses around multiple exception types before 3.14 or when binding with `as`.

## Resources and async

- Close files, clients and pools you own with a context manager or `finally`, even on failure or cancellation. Leave borrowed resources open.
- Provide shared pools and clients through context managers. Use one `async with` for fixed async resources and `AsyncExitStack` for a variable set.
- Never block the event loop. Use `await asyncio.sleep(delay)` for delays and async clients for network calls. Offload blocking I/O with `await asyncio.to_thread(...)`.
- Use `asyncio.TaskGroup` (3.11+) when a failure should cancel sibling tasks. Handle grouped errors with `except*`. On 3.15+, `tg.cancel()` ends the group early. For partial results, inspect exceptions returned by `gather(return_exceptions=True)`. Propagate cancellation.
- Reuse one HTTP client with an explicit timeout across requests and retries. Use the project's HTTP package for both clients and exceptions. Don't mix `httpx` and `httpx2` types.
- Retry only transient failures when the operation is safe to repeat. Limit attempts and back off between retries.

## Types and data

- Use `object` for unrestricted inputs. Reserve `Any` for types you cannot express. Accept abstract collections (`Sequence`, `Mapping`) and return concrete ones. Use `class Store[T]` on 3.12+ and `TypeVar` on older versions.
- Validate configuration, API requests and responses at the boundary. Prefer Pydantic unless it adds a dependency for a few settings.
- Use dataclasses internally (`frozen=True` for value objects, `slots=True` for many instances). Use `StrEnum` (3.11+) for fixed string sets, including environment names.
- Python 3.14+ defers annotations by default. Check how frameworks resolve them before removing quotes or `from __future__ import annotations`.

## Imports and testing

- Prefer `pathlib.Path`. Keep I/O out of module initialization. On 3.15+, consider module-level `lazy import` for expensive, rarely used dependencies. Keep startup checks and registration eager.
- Match the project's runner and async plugin (AnyIO or `pytest-asyncio`). With `asyncio_mode = "auto"`, omit `@pytest.mark.asyncio`.
- Assert return values, side effects or both. If a no-op could pass a valid `None` check, verify the state change or add a contrasting case.
- Strengthen tests that miss the regression within the task's scope. Report unrelated gaps without rewriting or deleting those tests.
- Run affected tests or a focused check for standalone code. Report skipped checks when the requested output format allows.
