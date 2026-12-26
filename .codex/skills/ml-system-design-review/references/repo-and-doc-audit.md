# Repo And Doc Audit

The skill reviews the design artifact and the implementation together. Either one can hide problems the other exposes.

## Finding Design Docs

Search likely locations and names:

- `README*`, `docs/**`, `design/**`, `architecture/**`, `rfcs/**`, `adr/**`, `memos/**`, `notebooks/**`.
- Files containing `design`, `architecture`, `proposal`, `prd`, `rfc`, `adr`, `experiment`, `evaluation`, `metrics`, `monitoring`, `runbook`.
- Issue/PR templates or contribution docs when the repo has no dedicated design folder.

If no design document is available, follow the repo-only procedure in [the review workflow](review-workflow.md). Separate observations from assumptions about intent.

## What To Inspect In Code

Map the implementation enough to compare it with the design:

- Data loading, ETL, feature generation, label construction.
- Train/validation/test split code.
- Baseline and model training code.
- Metric/loss computation.
- Experiment outputs, configs, notebooks, memos.
- Tests and smoke checks.
- Serving/inference API, batch jobs, model packaging.
- Monitoring, logging, dashboards, alert config.
- Deployment, CI/CD, rollback, runbooks.
- Ownership hints: CODEOWNERS, on-call docs, escalation docs.

For modern AI systems also inspect prompts/templates, retrieval code, index updates, tool schemas, permission checks, traces, and eval fixtures.

## Compare Doc Claims With Repo Evidence

Useful finding patterns:

- Doc promises temporal split; repo uses random split.
- Doc names business metric; repo only logs model metric.
- Doc claims baseline exists; repo trains only the complex model.
- Doc discusses leakage; repo builds future-looking features.
- Doc says monitoring exists; repo only logs request counts.
- Doc says fallback exists; code has no fallback path or untested fallback.
- Repo has useful safeguards absent from the doc, making the design hard to review or maintain.

## Evidence References

When possible, cite files and lines. If the relevant artifact is external or unavailable, state that explicitly and grade the uncertainty rather than inventing evidence.

Good evidence phrasing:

- `docs/design.md:42` defines a 30-day prediction horizon, but `src/split.py:18` validates on same-day labels.
- `configs/train.yaml:12` sets the model objective, but no document maps this loss to the business cost.
