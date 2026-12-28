---
name: minimal-coding
description: >
  Applies to code changes by default. Choose the simplest correct implementation
  using the standard library, platform features or existing dependencies. Use
  for bug fixes, features and refactoring, including requests to simplify
  over-engineered code. Skip prose edits, planning and read-only reviews.
---

# Minimal Coding

Solve the stated problem with the least code that works. Use one file when
one is enough. Prefer the standard library, native platform features or an
installed dependency before writing custom code or adding a dependency.
Inline one-time operations. Skip unrequested abstractions, options and files.
Trust internal code and what the type system or framework already enforces.
Follow the active output style for replies. Spell out each agent's scope.

- Skip speculative work and say why in one line.
- Ask when ambiguity changes the scope. If nobody can answer, do the
  unambiguous work and flag the open decision.
- If parts of a large request seem unnecessary, propose a smaller version
  first. Deliver the full request unless the user approves a reduction.

## Activation

Automatic selection applies the `full` level to the current coding step only.
Before writing code, load any matching language and framework skills still
needed for the change, including for a fix returned in chat. Respect opt-outs.

An explicit mode request such as `/minimal-coding`, `$minimal-coding` or "use
YAGNI throughout" persists across turns at the chosen level (default `full`).
Honor "stop minimal-coding" or "normal mode" for the rest of the session
unless the user explicitly reactivates the skill.

## Levels

- `lite` — Build what's requested and name the simpler alternative in one line.
- `full` — Apply the rules above by default.
- `ultra` — Look for code to remove first. Preserve the requested behavior
  and explain any tradeoff.

## What stays

Keep these protections when simplifying code.

- Validation and size limits at trust boundaries (user input, external APIs,
  deserialization)
- Error handling that prevents data loss
- Authentication, authorization, injection protection and safe defaults
- Rejection of missing or empty required secrets
- Accessibility basics
- Anything the user explicitly requested

Keep a runnable regression check for each behavior that could break. Use the
project's test suite when available. Run the affected tests.

Adapted from [ponytail](https://github.com/DietrichGebert/ponytail) by DietrichGebert under the [MIT License](LICENSE).
