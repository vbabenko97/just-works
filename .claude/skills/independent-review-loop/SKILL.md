---
name: independent-review-loop
description: Use when the user explicitly requests an independent reviewer to check a change, have the implementer fix findings, and re-review until a final verdict. Skip routine implementation, self-review and one-off reviews.
---

# Independent review loop

Run the loop without waiting for the user between rounds. Respect project approval gates, permissions and cost limits. Invocation authorizes independent review within the requested task. It does not expand permission to edit, commit, publish, deploy or change external trackers.

## Establish scope

Read the original request, acceptance criteria, project instructions and relevant code. Record the base revision, working branch, existing edits and what belongs to this task. Keep unrelated work out of the review and commit. If the task is review-only, return findings without making fixes.

For a trivial change with obvious acceptance criteria, skip SPEC and start at FULL after implementation and checks. For any other implementation, independent SPEC approval is mandatory before coding. An approved mockup, ticket or plan can supply the spec but cannot replace its review.

1. Write a bounded spec describing the behavior that changes, what stays unchanged and how to handle unsupported or ambiguous input. Use allowlists for closed sets. Include a scenario table with inputs, expected outcomes, refusals and errors where relevant.
2. Ask the independent reviewer to challenge the spec against the original requirements and propose adversarial inputs with expected outcomes. Resolve findings in at most two spec reviews. Stop for unresolved blockers or a material product decision.
3. After SPEC passes and any required human approval, freeze acceptance criteria. Only the user can authorize scope changes. Turn the agreed scenarios into tests before implementing. For behavior that needs manual verification, define reproducible checks and record observed outcomes.

## Select the reviewer

Use one independent, read-only reviewer per round. Keep the implementer responsible for edits and verification. Follow explicit user settings and host delegation rules. Give the reviewer access to the actual change without sending secrets or private data outside the authorized environment.

In T3 Code, check orchestrator capabilities before the first delegation. When supported and permitted, use a fresh `delegate_task` for each review with role `review`, isolation `shared`, provider instance `codex-devrain`, model `gpt-6.2-sol` and `reasoningEffort` set to `medium`. If that model is unavailable or delegation fails twice consecutively, use `gpt-6.1-sol` on the same provider when authorized and available. A HOLD is a successful review. Follow the host's wait instructions.

Elsewhere, use the host's independent reviewer when available. If a required reviewer or setting cannot be used, stop and report the gap. Never substitute self-review for independent approval.

## Choose the next review

Aim for one to three code reviews. Allow at most five code reviews, two SPEC reviews and one arbitration batch per task. The single same-thread response to objections per review does not consume another round. Count each request that reaches review even if its verdict is missing. Keep the count across revisions and handoffs.

| Previous outcome | Next action |
|---|---|
| Implementation and checks ready, no code review yet | FULL |
| FULL or FINAL passes | Finish if the exact candidate still qualifies |
| Code HOLD with evidence for a dispute | Settle objections on the frozen candidate before choosing the next mode |
| Remaining code HOLD or missing verdict | Address blockers or missing evidence, then FOCUSED |
| FOCUSED passes | FINAL on the same candidate |
| Candidate edited after any code pass | Recheck the edits, then FOCUSED before FINAL |

Reserve the last available code review for FINAL. If the required next mode cannot fit with its required FINAL, stop and report what remains unapproved. For example, an unresolved HOLD in round four leaves no room for both FOCUSED and FINAL. Never repeat a full review directly after HOLD or relabel it as FINAL.

Before each delegation, include one short line in the request with mode, round/limit, remaining budget, prior verdict and reason for this transition. Include the original requirements, mode boundaries, base and candidate identifiers, previous findings, fixes or objections, and verified check results for code reviews. Freeze each candidate during review. Use a commit or reproducible snapshot including new files. Give inspection instructions and the previous snapshot for a focused comparison. Resolve missing prerequisites before delegating.

- **SPEC** challenges the proposed behavior and feasibility of the planned checks. Assess implementation results later.
- **FULL and FINAL** cover the entire change against the original requirements, including preserved behavior. Update relevant documentation and inspect the final diff before verification. A passing first FULL is sufficient.
- **FOCUSED** covers only prior findings, counterevidence, changes since review, equivalent failure paths, affected callers and regressions from the fixes. Do not request another whole-change audit. Report any incidentally discovered genuine blocker. A focused pass clears this scope only and cannot authorize a commit.

## Verify the candidate before spending a review round

Before FULL, FOCUSED and FINAL, the coordinating agent must personally verify the checks required at that stage. SPEC assesses the plan only.

1. Identify required checks from project instructions, CI and acceptance criteria. Include applicable lint, formatting, build and tests. For FOCUSED include mandatory local checks and regressions covering the fixes and equivalent paths. For FULL and FINAL cover the entire change. Only checks due at the current stage determine its verdict. Report publication-only CI as pending and enforce it when due.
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

## Resolve findings together

Ask the code reviewer to inspect the actual diff and relevant surrounding code. For each P0 or P1 require the violated requirement or supported behavior, location, impact, expected and actual outcome, evidence or reproduction, and base status (introduced, pre-existing or unknown). Separate optional suggestions and unrelated defects. Defer optional improvements after FULL. New preferences cannot become acceptance criteria.

Before submitting fixes for review, group findings by cause. Inspect equivalent paths in scope, fix confirmed instances together and add regression coverage for valid defects and adversarial cases. If a class recurs, pause delegation, explain why the earlier check missed it, reconsider the design and broaden verification across the affected cases. Resume only after checking the revised approach.

For intermittent failures, compare base and candidate under matching conditions where possible. Record failures and repeat counts separately. A failure alone does not establish a regression, and passing retries alone do not prove a fix. Report unresolved critical verification as a blocker.

## Settle objections before editing

Keep a short decision log in the conversation. Pass it to subsequent reviewers with each finding's ID, behavior, evidence or requirement, severity, disposition and reason. Reopen a settled finding only when changed code, new evidence, demonstrated impact or an overlooked mandatory requirement materially changes the assessment.

1. For a disputed HOLD, send all objections and counterevidence together to the original reviewer in the same thread. Request one reassessment and an updated verdict on the unchanged snapshot. Do not retry until someone agrees. If the thread is unavailable, keep the dispute unresolved.
2. If blockers remain disputed, use the one arbitration batch for the entire loop. Select a fresh independent read-only agent distinct from the implementer and reviewers using the reviewer settings above. Supply both positions, requirements, snapshot, checks and log. Ask only for a binding ruling per disputed ID with severity or dismissal, evidence and rationale. The arbitrator must not initiate another audit, change requirements or waive checks.
3. Keep HOLD for unresolved material risk, missing rulings or unavailable or exhausted arbitration. Fix upheld blockers through the normal review sequence. Ask the user only for a material product decision. The implementer cannot dismiss blockers.

## Decide whether to finish

Request exactly one verdict line per review or reassessment. Apply these rules in order to the assigned scope.

- `VERDICT: HOLD` for any open P0 or P1, unmet mandatory criteria, failed or incomplete required checks or incomplete review.
- `VERDICT: COMMIT WITH LIMITATIONS` when only P2 defects remain, with or without P3 suggestions. List and justify each limitation.
- `VERDICT: COMMIT` when no defects remain. P3 suggestions alone permit this verdict.

Only an independent reassessment or binding rulings resolving all remaining blockers can clear a disputed HOLD without edits. Apply the rulings to the original review and derive its effective verdict using the rules above. Preserve the original verdict and record the resolution separately. A completed FULL or FINAL on the unchanged snapshot can then pass without another round, even at the review limit. Arbitration cannot supply a missing verdict, complete an unfinished review or expand its scope.

A SPEC pass covers the plan only. A FOCUSED pass still requires FINAL. Any edit invalidates approval of the changed candidate.

Commit locally only when requested or already authorized, after a passing full review of the exact candidate and successful required checks. Otherwise leave the changes for the user. Follow repository commit conventions.

Report the change, acceptance results, checks run, spec and code review counts, reassessment and arbitration counts, actual reviewer and arbitrator models, last reviewer verdict verbatim, any rulings and effective verdict, accepted limitations, outstanding risks, unverified behavior and commit SHA if created.
