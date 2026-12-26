# Review Workflow

## Classify First

Before grading, name:

- Evidence may come from a document, an implementation, or both. Identify the mode before grading.
- Project stage: concept, design doc, prototype, pilot, production, maintenance.
- Domain and task type: forecasting, ranking/search, classification, regression, CV/OCR, NLP, RAG, agentic workflow, recommender, anomaly/fraud/risk scoring.
- Users and the decisions the system supports.
- Worst-case mistake and blast radius.
- Available evidence: design doc, repo, data docs, experiment logs, notebooks, dashboards, tests, incidents, monitoring, deployment config.
- Modern-AI triggers: LLMs, RAG, fine-tuning, agents, tool use, memory, autonomous actions, external connectors.

Scale rigor to stage. A concept needs a problem, value, risk, data feasibility, baselines and a validation plan. A production design also needs release, monitoring, fallback, incident response and maintenance.

## Evidence Pass

Read enough to answer these questions before judging:

- What problem is the system supposed to solve?
- What does the current workflow do without this system?
- What metric or decision improves if the system works?
- What data and labels exist, and where do they come from?
- What baseline is used as the comparison and possible fallback?
- How does evaluation mirror production information boundaries?
- How is the system trained, served, monitored and rolled back?
- Where does the repo contradict or extend the design doc?

Prefer evidence in this order: runnable code and configs, experiment artifacts, tests, design docs, README/memos, issue/PR discussion, remembered context.

## Reviewing a repository without a design document

Search the supplied locations and the repository first. If you have only code, continue with a repo-only review. Show what you checked, which claims the implementation supports and which intended requirements remain unknown.

Do not infer that a document does not exist elsewhere. Ask for a document only if it can resolve a material uncertainty. During unattended reviews, state the limitation and proceed. Use `insufficient evidence` when a required assessment cannot be made. A demonstrated critical problem still takes precedence.

## Grade And Triage

Use `rubrics.md` for letter grades. Do not let the gradecard bury the review. After grading, rank findings by severity and leverage:

- What blocks safe progress?
- What is the cheapest high-impact improvement?
- What uncertainty would change the design if answered?
- What good choices should not be rewritten away?

## Review Lenses

- Problem framing: user pain, current workflow, stakeholders, value, antigoals.
- Risk: cost of mistakes, second-order effects, human override, privacy/security, compliance.
- Metrics: business metric, model metric, loss, offline-online bridge, uncertainty.
- Data: sources, labels, quality, metadata, lineage, freshness, representativeness.
- Validation: split logic, leakage, time/group boundaries, golden sets, update policy.
- Baselines: constant/rule/simple/pretrained/vendor baselines and complexity gates.
- Error analysis: learning curves, residuals, cohorts, best/worst/corner cases.
- Pipeline: reproducibility, configs, artifacts, tests, experiment tracking, packaging.
- Features: hypotheses, stability, leakage, cost, interpretability, feature tests.
- Measurement: A/B hypothesis, split unit, MDE, uncertainty, controls, reporting.
- Integration: API, versioning, release, fallback, override, monitoring, incident response.
- Serving: latency, throughput, cost, scaling, platform, profiling.
- Operations. Check runbooks, dashboards, escalation and recovery. Cite named roles when provided. An unspecified owner alone is not a review finding.

For modern AI systems, also apply `modern-ai-systems.md`.

## Output Discipline

- Findings ordered by severity, immediately after the gradecard; do not bury them in coverage.
- Include evidence references when reviewing files.
- Phrase recommendations as concrete changes, not abstract advice.
- Separate blockers from improvements.
- Include praise only when tied to a specific design mechanism.
- Start with the scorecard in `output-templates.md`. Apply its verdict rules in order.
- The scorecard takeaway is a short, evidence-backed lesson the team can reuse.
