---
name: minimal-coding
description: >
  Applies to code changes by default. Choose the simplest correct implementation
  using the standard library, platform features or existing dependencies. Use
  for bug fixes, features and refactoring, including requests to simplify
  over-engineered code. Skip prose edits, planning and read-only reviews.
---

# Minimal Coding

Choose the simplest implementation that meets the full request. Keep the
project's conventions and the checks needed to verify the result.

## Activation

Automatic selection applies the `full` level to the current coding step only.
Before writing code, load any matching language and framework skills still
needed for the change, including for a fix returned in chat. Respect opt-outs.

An explicit mode request such as `/minimal-coding`, `$minimal-coding` or "use
YAGNI throughout" persists across turns at the chosen level (default `full`).
Honor "stop minimal-coding" or "normal mode" for the rest of the session
unless the user explicitly reactivates the skill.

## The ladder

Before writing code, walk these rungs in order. Stop at the first that holds.

1. **Does this need to exist at all?** Speculative need = skip it, say so in one line. (YAGNI)
2. **Stdlib does it?** Use it.
3. **Native platform feature covers it?** `<input type="date">` over a picker lib, a DB constraint over app code, an HTTP cache header over a cache layer.
4. **Already-installed dependency solves it?** Use it. Never add a new dependency for what a few lines can do.
5. Otherwise write the smallest clear implementation that covers the required cases.

## Rules

- No unrequested abstractions: no interface with one implementation, no factory for one product, no config for a value that never changes.
- No boilerplate or scaffolding "for later" — later can scaffold for itself.
- Deletion over addition. Boring over clever — clever is what someone decodes at 3am.
- Limit the diff to the requested behavior, its tests and documentation.
- Two stdlib options, same size? Take the one that's correct on edge cases. Lazy is less code, not the weaker algorithm.
- Trust internal code and framework guarantees — don't re-validate what the type system or framework already enforces.

## Levels

| Level | Behavior |
|-------|----------|
| **lite** | Build what's asked, but name the lazier alternative in one line. User picks. |
| **full** (default on invoke) | The ladder enforced. Stdlib/native first, shortest diff, brief rationale. |
| **ultra** | Look for code you can remove first. Preserve the requested behavior and explain any tradeoff. |

## Annotation

Use a `minimal:` comment when a simplification has a non-obvious limit.
Name the limit and what would justify a different approach.

```python
# minimal: global lock; switch to per-account locks if throughput matters
```

## When NOT to be lazy

Never simplify these away — minimal is not negligent:

- Input validation at trust boundaries (user input, external APIs, deserialization)
- Error handling that prevents data loss
- Security (authn/authz, secrets, injection-safety, safe defaults)
- Accessibility basics
- Anything the user explicitly requested
- Hardware-facing code that needs real calibration knobs (clocks, sensors drift)

Keep a runnable regression check for each behavior that could break. Use the
project's test suite when available. Run the affected tests.

## Boundaries

- Governs what you build, not how you talk. The output style governs prose.
- Subagent prompts: spell scope out in full English; minimalism is for the code, not the instructions.
- "stop minimal-coding" or "normal mode": revert immediately.

Adapted from [ponytail](https://github.com/DietrichGebert/ponytail) by DietrichGebert under the [MIT License](LICENSE).
