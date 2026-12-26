# Rubrics

Use letter grades. A grade is a review aid, not the review itself.

Global anchors:

- A: specific, evidence-backed, operationally useful, and tied to tradeoffs.
- B: reviewable and plausible, with enough evidence to support a decision, but with remaining operational detail or tradeoff gaps.
- C: named and directionally reasonable, but incomplete, generic, or weakly supported.
- D: shallow label with little mechanism; the team would mostly be building from assumptions.
- F: missing, unsafe, contradictory, or too vague to review.

Use `+` or `-` for meaningful nuance:

- Add `+` when a section exceeds the anchor on stage-critical evidence.
- Add `-` when a material caveat could change the design decision.
- Avoid `A+` unless the artifact has measured production evidence, explicit tradeoffs, and a maintenance loop.
- Lead the findings with unresolved critical issues and stage-critical `F` or `D` grades. Apply the verdict rules below before reporting an average.

## Base MLSD Gradecard

Ten dimensions. This table is the single source for the base gradecard rows: report one row per dimension, in this order. Modern AI systems add one optional row, graded per `modern-ai-systems.md`. Within a merged dimension, grade the weakest stage-critical facet and name it in the one-line reason. Templates may also use `n/a (stage)` for stage-irrelevant dimensions and `not fairly gradeable` when evidence does not support a grade; these are explicit non-grades, not letter grades.

| Dimension | F | D | C | B | A |
|---|---|---|---|---|---|
| Problem framing, goals & antigoals | Starts with model/tech; no success criteria or scope | Basic task named; generic goals | Problem, users, and a measurable goal or rough scope named | Current workflow, value, goals, scope, and key exclusions are clear | Quantified pain, stakeholders, why now, antigoals, tradeoffs, minimum viable target |
| Cost of mistakes & risk | Not discussed | Generic FP/FN mention | Concrete failure modes | Error costs tied to user or business harm | Asymmetric costs, second-order effects, and mitigation path |
| Prior work, build/buy & baselines | Single chosen solution, no baseline | Alternatives named without comparison; one trivial baseline | Plausible alternatives listed; baseline exists but weakly used | Alternatives compared on value/cost/risk; several baselines compare complexity | Prior attempts and build/vendor/open-source economics; baselines support smoke test, fallback, and complexity gate |
| Metrics, loss & measurement | Generic accuracy/F1/RMSE; no experiment plan | Metrics named; hypothesis only | Metrics tied to the task; experiment metrics and split described | Online/business metric and offline proxy connected; controls, duration, and reporting outlined | Online metric, offline proxy, loss, uncertainty; MDE, alpha/beta, CIs, segment effects, recommendation |
| Data, labels & features | Assumes data exists; feature list only | Sources listed; some feature candidates | Sources and labels described; feature candidates with partial rationale | Quality, freshness, privacy, and ownership covered; feature cost, stability, and leakage discussed | Lineage, metadata, QA, cold-start, representativeness; feature hypotheses with leakage/stability/cost checks and selection plan |
| Validation & leakage | Random split or absent | Standard split named | Split fits obvious constraints | Split matches major production boundaries | Mirrors production knowledge boundary, leakage reviewed, update policy |
| Error analysis | Final metric only | Manual examples | Curves, residuals, or cohorts started | Failure modes are actionable | Convergence, residuals, cohorts, worst/corner cases, artifacts |
| Training pipeline & reproducibility | Notebook/ad hoc | Scripts with weak tracking | Structured runnable path | Versioned configs and artifacts | Versioned configs, data, artifacts, reports, smoke/component tests |
| Serving, integration & release | Ends at model; serving ignored | Deployment or platform mentioned | API/release basics; latency/throughput/cost considered | Fallback or rollback considered; scale and reliability tradeoffs covered | Versioning, rollback, shadow/canary where useful, overrides; profiling-first plan, scale margins, security/privacy |
| Monitoring, ownership & maintenance | Accuracy or uptime only | Basic infrastructure metrics | Software, data and model metrics with response guidance | Thresholds, runbooks and escalation paths | Segment and drift alerts, investigation, recovery and runbook tests |

## Verdict Mapping

Follow [the verdict rules](output-templates.md#verdict) in order. Unresolved critical findings veto approval. Otherwise, use `insufficient evidence` when required safety or validation checks cannot be assessed or no rows are gradeable. Only then may the average determine the verdict. Exclude `n/a (stage)` and `not fairly gradeable` rows. Apply the stage adjustment before grading.

## Stage Adjustment

A production candidate needs runbooks, monitoring, fallback and rollback procedures. An early concept may defer them. Assess whether the response and escalation procedures work. A missing person's name alone never lowers a grade. Use roles or names only when the evidence supplies them.

Decide stage relevance explicitly before grading each dimension:

- Stage-irrelevant and unaddressed: `n/a (stage)`, excluded from the verdict average. A missing serving/inference design in an obvious prototype is `n/a (stage)`, not `F`.
- Stage-irrelevant but addressed anyway — a solution, a doc section, or an explicit deferral ("not doing this yet, revisit at pilot"): grade what is written. A credible deferral with a revisit trigger is a good decision, not a gap.
- For a stage-relevant dimension, distinguish an observed omission from unavailable evidence. A demonstrated missing control warrants a low grade. Mark unavailable evidence `not fairly gradeable` and apply the verdict rules above.

Minimum acceptable by stage:

| Stage | Minimum useful evidence |
|---|---|
| Concept | Problem, value, stakeholders, cost of mistakes, why ML, data feasibility, simplest baseline |
| Design doc | Goals/antigoals, metrics/loss, data plan, validation, baseline, risks, rollout direction |
| Prototype | Runnable baseline, first validation, data QA, error examples, experiment notes |
| Pilot | Offline-online bridge, fallback, monitoring, escalation path, pilot cohort, A/B or shadow plan |
| Production | Release/rollback, incident response, dashboards, runbooks, drift handling and recovery |
| Maintenance | Regression tracking, retraining/update policy, docs freshness, bus-factor mitigation |

## Grade Interpretation

- F means the reviewer cannot rely on the design.
- D means the team knows the word but not the mechanism.
- C means the section can start a review but cannot yet carry a key decision alone.
- B means the section can support a decision with caveats.
- A means the section can survive production ambiguity.

When a dimension grades `F` or `D` and the project stage depends on it, make it a finding. When a dimension grades `C`, consider whether the missing evidence would change the design. When a dimension grades `A`, consider praising the specific mechanism.
