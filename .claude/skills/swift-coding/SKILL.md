---
name: swift-coding
description: Apply when writing or editing Swift (.swift) files. Behavioral corrections for error handling, concurrency, memory management, type safety, protocol-oriented design, security defaults, and common antipatterns.
---

# Swift Coding

Project conventions override these defaults. Read 2-3 nearby files first. Check `Package.swift` or the `.xcodeproj` for the Swift version, language mode, deployment targets, strict concurrency level, default actor isolation and, on Swift 6.2+, `NonisolatedNonsendingByDefault`.

## Never rules

- **Never force unwrap (`!`) or `try!` outside tests**, `@IBOutlet`, and provable programmer errors (a hard-coded URL literal) with an explaining comment. Use `guard let`, `if let`, `??`, `do`-`catch`, or `try?`.
- **Never use a bare `catch { }` that swallows the error.** Catch specific types, or log and rethrow.
- **Never leave shared mutable state unprotected.** Swift 6 diagnoses unisolated mutable globals and statics. Check whether the module already isolates them to `@MainActor`. Prefer an actor for shared state or pass a separate instance to each consumer.
- **Never block `@MainActor`.** Keep blocking I/O and heavy computation off the main actor. With `NonisolatedNonsendingByDefault`, a nonisolated `async` function runs on the caller's actor. Use `@concurrent` (Swift 6.2+) on an async function that should run off that actor.
- **Never `print()` in production code.** Use `os.Logger`: it is filterable, structured, and searchable in Console.app.
- **Never generate key material by hand.** Use CryptoKit (`SymmetricKey(size:)`) or `SecRandomCopyBytes` for keys, tokens, and session IDs. `SystemRandomNumberGenerator` and `Int.random(in:)` are fine for general use.
- **Never use `Any` or `AnyObject` where a protocol or generic works.** Prefer generics, `some`, or `any` with a specific protocol.
- **Default to `struct`.** Use `class` only for reference semantics, identity, inheritance, or Objective-C interop.

## Closure capture and memory

Use `[weak self]` (or `[unowned self]` when the closure cannot outlive `self`) only when a retain cycle is possible: `self` stores the closure (directly or through an object it owns) and the closure uses `self`. Typical cases are closures kept in properties, long-lived callbacks and observers, and `Task` loops that never finish. Do not add it to non-escaping closures, one-shot `Task { }` bodies, `TaskGroup` child tasks, or closures `self` does not retain; it only adds optional unwrapping. After a weak capture, unwrap with `guard let self else { return }` before doing work. A capture list such as `[currentCount]` snapshots a value at closure creation. Delegates are `weak var` with an `AnyObject` protocol. (Source: The Swift Programming Language, "Automatic Reference Counting", strong reference cycles for closures.)

## Error handling

Propagate with `throws` through internal layers and handle at the outermost boundary that can act on it. Use `Result` only to store an outcome, cross a non-throwing boundary, or wrap a callback API that cannot be made `async`. Use typed throws (`throws(ValidationError)`, Swift 6) when callers should handle a specific error type without erasure. Use `guard` for early exits and `defer` for cleanup (file handles, locks, restoring state).

## Concurrency

- Prefer structured concurrency (`async let`, `TaskGroup`) for work scoped to a function; child tasks are cancelled with their parent. Use unstructured `Task { }` only for fire-and-forget work or to bridge from synchronous code.
- Use actors for shared mutable state and `@MainActor` for UI work (on the type when every member needs it, on individual methods otherwise).
- Use `Sendable` for values shared across isolation boundaries. Swift can infer it for internal structs and enums outside the public ABI and for frozen public ones when all stored and associated values are `Sendable`. Declare it explicitly on public nonfrozen types. A `sending` parameter (Swift 6+) can transfer a non-`Sendable` value if the caller gives up access.
- For checked `Sendable` conformance on a class, make it `final` with `let` properties of `Sendable` types and no superclass other than `NSObject`. Protect mutable state with a `let` holding a `Synchronization.Mutex` (iOS 18+, macOS 15+). Use `@unchecked Sendable` only with documented synchronization the compiler cannot check.
- Check `try Task.checkCancellation()` inside long loops.
- `some` returns one hidden concrete type and keeps optimizations. Reserve `any` for heterogeneous collections and genuinely dynamic dispatch.

## Data modeling and SwiftUI

Use `Codable` structs (declared `Sendable`) for API payloads and enums with associated values for fixed state sets. For SwiftUI state, use `@Observable` (Swift 5.9+, iOS 17+, macOS 14+) where available. Views track the properties they read. Isolate UI-bound models to `@MainActor`. Keep `ObservableObject` and `@Published` for earlier targets.

## Pattern matching

Add `@unknown default` when switching over a nonfrozen enum from an external module, so the compiler warns when a new case ships. Switch over frozen enums without a default, so a newly added case produces a compile error.

## Testing

Use Swift Testing (`@Test`, `#expect`, `#require`, `@Suite`, `arguments:` for parameterized tests) for new tests; use XCTest for UI tests and projects standardized on it.

A test may check for `nil`, an empty result, or a side effect. If it misses the regression it should catch, strengthen its setup or assertions within the task's scope. Report gaps in unrelated tests without rewriting or deleting them.

## Concurrency migration (Swift 6)

Enable strict concurrency incrementally: `-strict-concurrency=targeted`, then `complete`, then Swift 6 language mode. Fix bottom-up, starting with leaf modules; mark cross-isolation closures `@Sendable`. Use `nonisolated` on actor members that touch only immutable or `Sendable` state.
