---
name: independent-review-loop
disable-model-invocation: true
description: Use when the user explicitly requests an independent reviewer to check a change, have the implementer fix findings, and re-review until a final verdict. Skip routine implementation, self-review and one-off reviews.
---

# Independent review loop

Run the loop without waiting for the user between rounds. Respect project approval gates, permissions and cost limits. Invocation authorizes independent review within the requested task. It does not expand permission to edit, commit, publish, deploy or change external trackers.

## Establish scope

Read the original request, acceptance criteria, project instructions and relevant code. Record the base revision, working branch, existing edits and what belongs to this task. Keep unrelated work out of the review and commit. If the task is review-only, return findings without making fixes.

Choose the review path from the whole task before coding. Record the target stage, risk, reason and budget in the conversation. Follow stricter project gates and explicit user limits. If the scope proves riskier, escalate the checks without resetting counts or silently increasing the budget.

| Task | Independent SPEC | Code review limit | After fixes |
|---|---|---|---|
| Documentation or cosmetic changes with no behavior change | Skip | 3 | Aim for one FULL. A local correction can finish at FOCUSED. |
| Ordinary isolated work with clear criteria and unchanged contracts | Only for unresolved design risk or when required | 3 | A local correction can finish at FOCUSED. |
| Complex or high-impact work, including business logic, routing, state transitions, contracts, architecture, access control, security or data integrity | Required before coding | 5 | FOCUSED then FINAL |

Use the higher risk when categories overlap. A passing first FULL suffices on any path unless the project requires more. A change to instructions that controls actions counts as behavior.

Define what changes, what must stay unchanged and what to do with ambiguous or unsupported input. Reuse an existing ticket, plan or mockup when sufficient. When SPEC is required, ask an independent reviewer to challenge behavior, feasibility and proposed checks with adversarial cases. Allow at most two SPEC rounds. Stop for unresolved blockers or a material product decision. Freeze acceptance criteria after required approvals. Only the user can change scope.

## Self-check before FULL

Derive checks from acceptance criteria and failure modes before implementation. For behavior changes, record a compact scenario matrix with input, relevant prior state, expected outcome and actual result. Automate reproducible cases where practical. For manual checks include steps and observed outcomes. Scale the matrix to the change.

For conversational or stateful behavior, test transitions from each affected state, including pending clarification and a completed answer. Cover continuation, explicit overrides, ambiguity, conflicting inputs, topic changes and relevant combinations. Check what is retained, replaced or cleared, the route taken and any unintended action. For example, try a date alone after both a question and a result, then combine a specific date with a conflicting range. Use parameterized tests for equivalent variants. Resolve failures before delegation.

## Select the reviewer

Use one independent, read-only reviewer per round. Keep the implementer responsible for edits and verification. Follow explicit user settings and host delegation rules. Give the reviewer access to the actual change without sending secrets or private data outside the authorized environment.

In T3 Code, check orchestrator capabilities before the first delegation. When supported and permitted, use a fresh `delegate_task` for each review with role `review`, isolation `shared`, provider instance `codex-devrain`, model `gpt-6.2-sol` and `reasoningEffort` set to `medium`. If that model is unavailable or delegation fails twice consecutively, use `gpt-6.1-sol` on the same provider when authorized and available. A HOLD is a successful review. Follow the host's wait instructions.

Elsewhere, use the host's independent reviewer when available. If a required reviewer or setting cannot be used, stop and report the gap. Never substitute self-review for independent approval.

## Choose the next review

Use the limits above and at most one arbitration batch per task. FULL, FOCUSED and FINAL share the code budget. The single same-thread response to objections per review does not consume another round. Count each request that reaches review even if its verdict is missing. Keep the count across revisions and handoffs.

| Previous outcome | Next action |
|---|---|
| Implementation and checks ready, no code review yet | FULL |
| FULL or FINAL passes | Finish if the exact candidate still qualifies |
| Code HOLD with evidence for a dispute | Settle objections on the frozen candidate before choosing the next mode |
| Code HOLD with confirmed blockers | Check [recurring blockers](#handle-recurring-blockers) before editing or delegating. Once cleared to proceed, fix the shared causes, verify and run FOCUSED. |
| Missing verdict or incomplete review | Restore missing evidence and complete the same mode. If edits follow an incomplete FULL or FINAL, require FOCUSED and a complete FINAL. |
| FOCUSED passes | Finish only if the local correction rule below applies. Otherwise run FINAL on the same candidate. |
| Candidate edited after approval | Invalidate approval, verify edits and run FOCUSED. Apply the same finish rule. |

A FOCUSED pass may finish only when a complete FULL examined the full scope, the task remains low risk, and the independent reviewer confirms all cumulative edits since FULL are local corrections with unchanged contracts and no wider effects. Require evidence for all original criteria and all checks due for approval on the current candidate. If uncertain, require FINAL. Never use this exception for a complex task, an incomplete full assessment or a project requiring FINAL.

Before spending a round, check that the required sequence fits. Reserve a slot for FINAL whenever required. For example, after a complex fourth-round HOLD with five slots total, stop before another delegation. A local correction may use its last slot for FOCUSED. If the budget cannot cover the remaining checks, report the open findings, evidence and minimum remaining reviews. Exhaustion never grants approval. Never rename a focused review to satisfy FINAL.

Before each delegation, include one short line in the request with risk, target stage, mode, round/limit, remaining budget, prior verdict and reason for this transition. Include the original requirements, mode boundaries, base and candidate identifiers, previous findings, fixes or objections, and verified check results for code reviews. Freeze each candidate during review. Use a commit or reproducible snapshot including new files. Give inspection instructions and the previous snapshot for a focused comparison. Resolve missing prerequisites before delegating.

- **SPEC** challenges the proposed behavior and feasibility of the planned checks. Assess implementation results later.
- **FULL and FINAL** cover the entire change against the original requirements, including preserved behavior. Update relevant documentation and inspect the final diff before verification.
- **FOCUSED** covers only prior findings, counterevidence, changes since review, equivalent failure paths, affected callers and regressions from the fixes. Do not request another whole-change audit. Report any incidentally discovered genuine blocker. Ask the reviewer to state whether the cumulative edits satisfy the local correction rule and why.

## Verify the candidate before spending a review round

Before FULL, FOCUSED and FINAL, the coordinating agent must personally verify the checks required at that stage. SPEC assesses the plan only.

1. Identify required checks from project instructions, CI and acceptance criteria. Include applicable lint, formatting, build and tests. For FOCUSED include mandatory local checks and regressions covering the fixes and equivalent paths. For FULL, FINAL and any potentially closing FOCUSED verify the entire change. Only checks due at the current stage determine its verdict. Report publication-only CI as pending and enforce it when due.
2. Freeze the checkout before testing. Identify the base and exact candidate, including staged, unstaged and relevant untracked files. A HEAD SHA alone cannot identify a dirty tree.
3. Run fast required checks such as lint yourself first. For heavy checks, use one runner. Personally inspect the original output or CI job, keeping raw logs out of the reviewer request. Verify the working directory, revision, command, exit status and result summary, including failures, skipped tests and expected coverage. An implementer's assurance, a partial log or a successful wrapper hiding a failed command is insufficient.
4. Confirm the snapshot still matches after checks and immediately before delegation. Reuse verified results across rounds only for identical inputs, environment and check scope. Run any missing checks. After edits, refresh the snapshot and verify again. If evidence conflicts, investigate and repeat the disputed check directly when permitted.
5. If a required pre-review check fails, is incomplete or lacks trustworthy evidence, do not delegate or spend a round. Fix and recheck within scope. If blocked, report the exact gap. Respect permission and cost limits. Include concise evidence in the review request with the snapshot ID, working directory, commands, statuses and results. Share only a sanitized summary.

## Classify findings by impact

| Severity | Evidence required | Blocks approval |
|---|---|---|
| P0 Critical | Data loss or corruption, a security breach, unauthorized action or critical outage | Yes |
| P1 Major | An unmet mandatory criterion (even on base), materially wrong result, material regression in supported behavior, credible material security, privacy or integrity risk, or missing verification essential to correctness | Yes |
| P2 Minor | A concrete, limited defect that leaves the task practical and accessible without violating a mandatory criterion | No |
| P3 Suggestion | An optional improvement or preference without a demonstrated defect | No |

For each blocker, say what users cannot do, what decision or harm could result, or which mandatory requirement fails. A workaround matters only if accessible, reliable and practical. An undocumented preference, speculative edge case or isolated noncritical test failure alone cannot justify a blocker. Report unrelated base defects separately. A materially wrong result still blocks even when the spec omitted the case.

Judge readiness for the requested stage. On Dev, an explicitly allowed limitation can pass when the system safely clarifies or withholds an unsupported answer and explains why. Verify that fallback. Silently changing the requested period, metric or action can still be P1. Apply mandatory criteria and safety rules at every stage. Report outstanding production checks separately. A Dev verdict grants no production approval.

## Resolve findings together

Ask the code reviewer to inspect the actual diff and relevant surrounding code. For each P0 or P1 require the violated requirement or supported behavior, location, impact, expected and actual outcome, evidence or reproduction, and base status (introduced, pre-existing or unknown). Separate optional suggestions and unrelated defects. Defer optional improvements after FULL. New preferences cannot become acceptance criteria.

Before submitting fixes for review, group findings by cause. Inspect equivalent paths in scope, fix confirmed instances together and add regression coverage for valid defects and adversarial cases.

For intermittent failures, compare base and candidate under matching conditions where possible. Record failures and repeat counts separately. A failure alone does not establish a regression, and passing retries alone do not prove a fix. Report unresolved critical verification as a blocker.

## Handle recurring blockers

After settling objections, check for recurrence before patching or requesting another code review. Group upheld blockers by the rule that failed, even when the input, location or wording changes. In the decision log, record that rule, the code rounds where it failed and the attempted fixes. Carry the history across unrelated rounds and handoffs.

Count an initial finding once. Count a recurrence only when a later code round confirms the same failure after an attempted fix. Multiple examples in one round, a reassessment on the same snapshot, arbitration and repeated reports without a fix add no occurrences. Exclude withdrawn or dismissed findings.

| Confirmed appearances of the same failure | Required action |
|---|---|
| First | Resolve the confirmed cases together. |
| Second (first recurrence) | Pause code review. Identify the shared cause, explain why the checks missed it and inspect equivalent paths before fixing it. |
| Third or later (second or later recurrence) | Stop both patching and code review for this failure. The coordinator must reassess the architecture before another fix. |

During the architectural pause, record the failed assumption and the boundaries it affects. Compare keeping the current design with at least one structural alternative. Specify how to handle ambiguous or unsupported inputs and how to test the original failure, new variants and unaffected behavior. Record the chosen approach and why it addresses the cause under the agreed criteria. A new example or a larger test matrix alone cannot clear the pause.

Resume implementation only when the cause and criteria are clear and any design blockers are settled. A changed high-risk design needs an independent SPEC pass within the remaining SPEC budget before coding. Stop if that budget is insufficient or if a scope or authority change needs the user's decision.

For any recurrence, attach the analysis and actual regression results to the next code review. Keep all round counts. Resume the approval loop only when the required sequence fits the remaining code budget, including FOCUSED and FINAL for high-risk changes. The user can authorize local redesign and testing separately while code review stays paused. The same design checks apply. Local work grants no approval or permission to publish.

## Settle objections before editing

Keep a short decision log in the conversation. Pass it to subsequent reviewers with each finding's ID, behavior, evidence or requirement, severity, disposition and reason. Reopen a settled finding only when changed code, new evidence, demonstrated impact or an overlooked mandatory requirement materially changes the assessment.

1. For a disputed HOLD, send all objections and counterevidence together to the original reviewer in the same thread. Request one reassessment and an updated verdict on the unchanged snapshot. Do not retry until someone agrees. If the thread is unavailable, keep the dispute unresolved.
2. If blockers remain disputed, use the one arbitration batch for the entire loop. Select a fresh independent read-only agent distinct from the implementer and reviewers using the reviewer settings above. Supply both positions, requirements, snapshot, checks and log. Ask only for a binding ruling per disputed ID with severity or dismissal, evidence and rationale. The arbitrator must not initiate another audit, change requirements or waive checks.
3. Keep HOLD for unresolved material risk, missing rulings or unavailable or exhausted arbitration. Check upheld blockers for recurrence before continuing the review sequence. Ask the user only for a material product decision. The implementer cannot dismiss blockers.

## Decide whether to finish

Request exactly one verdict line per review or reassessment. Apply these rules in order to the assigned scope.

- `VERDICT: HOLD` for any open P0 or P1, unmet mandatory criteria, failed or incomplete required checks or incomplete review.
- `VERDICT: COMMIT WITH LIMITATIONS` when only P2 defects remain, with or without P3 suggestions. List and justify each limitation.
- `VERDICT: COMMIT` when no defects remain. P3 suggestions alone permit this verdict.

Only an independent reassessment or binding rulings resolving all remaining blockers can clear a disputed HOLD without edits. Apply the rulings to the original review and derive its effective verdict using the rules above. Preserve the original verdict and record the resolution separately. Apply the normal finish rule for the original mode on the unchanged snapshot, even at the review limit. Arbitration cannot supply a missing verdict, complete an unfinished review or expand its scope.

A SPEC pass covers the plan only. Any edit invalidates approval of the changed candidate.

Commit locally only when requested or already authorized, after FULL, FINAL or an eligible closing FOCUSED passes for the exact candidate with all required checks successful. Otherwise leave the changes for the user. Follow repository commit conventions.

Report the change, acceptance results, checks run, spec and code review counts, reassessment and arbitration counts, actual reviewer and arbitrator models, last reviewer verdict verbatim, any rulings and effective verdict, accepted limitations, outstanding risks, unverified behavior and commit SHA if created.
