---
name: independent-review-loop
description: Use when the user explicitly requests an independent reviewer to check a change, have the implementer fix findings, and re-review until a final verdict. Skip routine implementation, self-review and one-off reviews.
---

# Independent review loop

Run the loop without waiting for the user between rounds. Respect project approval gates, permissions and cost limits. Invocation authorizes independent review within the requested task. It does not expand permission to edit, commit, publish, deploy or change external trackers.

## Establish scope

Read the original request, acceptance criteria, project instructions and relevant code. Record the base revision, working branch, existing edits and what belongs to this task. Keep unrelated work out of the review and commit. If the task is review-only, return findings without making fixes.

For a trivial change with obvious acceptance criteria, go straight to implementation and verification. Otherwise:

1. Write a bounded spec describing the behavior that changes, what stays unchanged and how to handle unsupported or ambiguous input. Use allowlists for closed sets. Include a scenario table with inputs, expected outcomes, refusals and errors where relevant.
2. Ask the independent reviewer to challenge the spec against the original requirements and propose adversarial inputs with expected outcomes. Resolve findings in at most two spec reviews. Stop for unresolved blockers or a material product decision.
3. After any required human plan approval, turn the agreed scenarios into tests before implementing. For behavior that needs manual verification, define reproducible checks and record observed outcomes.

## Select the reviewer

Use one independent, read-only reviewer per round. Keep the implementer responsible for edits and verification. Follow explicit user settings and host delegation rules. Give the reviewer access to the actual change without sending secrets or private data outside the authorized environment.

In T3 Code, check orchestrator capabilities before the first delegation. When supported and permitted, use a fresh `delegate_task` for each review with role `review`, isolation `shared`, provider instance `codex-devrain`, model `gpt-6.2-sol` and `reasoningEffort` set to `medium`. If that model is unavailable or delegation fails twice consecutively, use `gpt-6.1-sol` on the same provider when authorized and available. A HOLD is a successful review. Follow the host's wait instructions.

Elsewhere, use the host's independent reviewer when available. If a required reviewer or setting cannot be used, stop and report the gap. Never substitute self-review for independent approval.

## Review and fix

Give each reviewer the original requirements, base and candidate revisions, how to inspect pending edits including new files, scope, verification results, prior findings and any objections. Freeze the candidate during review. Identify it by commit or a reproducible snapshot of the actual changes.

For a spec review, ask the reviewer to inspect the proposed behavior, coverage and feasibility of the planned checks. A passing verdict at this stage means the plan covers the requirements and has no unresolved blockers. Implementation and test results are assessed later.

For a code review, ask the reviewer to inspect the diff and relevant surrounding code directly. For each concrete defect, request severity, location, reproduction, expected and actual behavior, and whether it reproduces on the base. Separate unrelated pre-existing defects and optional suggestions. Require exactly one final verdict line from the choices below for either review.

1. Review the full change first. A passing full review already counts as the final review if the candidate stays unchanged.
2. Fix the underlying cause. Add regression coverage for each valid in-scope finding and adversarial case. If the same defect class recurs, reconsider the design. Preserve requirements, tests and supported behavior. Challenge disputed findings with evidence and ask the reviewer to reassess them.
3. Focus intermediate reviews on the fixes, affected callers and regressions. Reserve the last available round for a full review of the final candidate against the original requirements. A passing focused review alone cannot authorize completion.
4. After round three, prioritize blockers and defer optional improvements. Allow at most six code reviews in total, including the final full review. Stop early when the final checks and verdict permit it. If the budget runs out without approval, report the remaining issues and stop.

## Decide whether to finish

P1 blocks completion. This includes unmet acceptance criteria even on the base branch, wrong in-scope results, data loss or corruption, unauthorized access, regressions in supported behavior, missing critical verification and required checks broken by the change. P2 covers non-blocking defects. Unrelated base defects do not block this task. Report them separately.

- `VERDICT: COMMIT` means the requirements and checks pass with no open in-scope defects.
- `VERDICT: COMMIT WITH LIMITATIONS` requires the same checks and acceptance criteria. The reviewer must list and justify each remaining P2 limitation.
- `VERDICT: HOLD` blocks approval. Only the reviewer can lift it after reassessment.

For a spec review, a passing verdict permits moving to the next authorized step only. For code, run affected checks, inspect the final diff and update relevant documentation before the final full review. If the verdict conflicts with the evidence or is missing, seek reassessment within the budget. Never downgrade a HOLD or accept a P1. Any change to the reviewed content requires renewed approval.

Commit locally only when requested or already authorized, after a passing full review of the exact candidate and successful required checks. Otherwise leave the changes for the user. Follow repository commit conventions.

Report the change, acceptance results, checks run, spec and code review counts, actual reviewer models, final verdict verbatim, accepted limitations, outstanding risks, unverified behavior and commit SHA if created.
