# Output Template

One template for every review, in two parts:

1. **Scorecard** — approximately one screenshot-friendly page carrying the verdict. Every review produces it.
2. **Comments** — one or a few pages of findings and recommendations after the scorecard. A quick pass may stop at the scorecard; a full review fills every applicable comments section.

Keep findings concrete and ordered by severity.

## Verdict

Apply the first matching rule. Critical findings veto approval even if all other dimensions score A.

1. Any unresolved critical finding, including data leakage, means **needs improvement**. A score of 3.6 from nine A grades and one F for leakage still fails this check.
2. If no row can be fairly graded, or evidence is missing for a required safety or validation check, use **insufficient evidence**. Do not compute an average or give approval.
3. Otherwise, compute the gradecard average:

   - Map each graded row to points: A = 4.0, B = 3.0, C = 2.0, D = 1.0, F = 0.0; `+` adds 0.3 and `-` subtracts 0.3. Skip `n/a (stage)` and `not fairly gradeable` rows; include the Modern AI row when graded.
   - Average the points across the remaining rows.
   - Read the verdict off the average:
   - 3.0 and higher (B and above): **approve**
   - At least 2.3 and below 3.0 gives **approve with concerns**.
   - below 2.3 (C and below): **needs improvement**

Show an average only when calculated. Lead the comments with the critical findings and how to verify each fix.

## Part 1: Scorecard

A self-contained markdown block the team can screenshot or paste into Slack, a PR, or a wiki. Fill every field; keep the attribution line at the top intact and unmodified — it stays small text, never a header.

Save the filled scorecard as a standalone markdown file only when the user asks for it or the project requires one. Report the saved path.

```markdown
*Reviewed with [ml-system-design-review](https://github.com/ML-SystemDesign/MLSystemDesign/tree/main/skills) · [ML System Design](https://arseny.info/ml_design_book) by Kravchenko and Babushkin*

## ML System Design Scorecard: <project name>

**Verdict:** <approve | approve with concerns | needs improvement | insufficient evidence> <(avg points) only when calculated> · <stage>, <domain>, <risk class>
**Critical findings:** <count, or none>

| Dimension | Grade | Why |
|---|---|---|
| <one row per rubrics.md dimension, in table order> | <A-F with optional +/-, n/a (stage), or not fairly gradeable> | <short reason> |
| <Modern AI systems, only if applicable> | <A-F with optional +/-> | <short reason> |

**Top fix:** <single highest-leverage action>
**Takeaway:** <the review's book-backed takeaway, one sentence>
```

## Part 2: Comments

Follows the scorecard in the report (not included in the saved scorecard file). Skip sections with nothing to say rather than padding them.

```text
Evidence reviewed: <docs, repo paths, unavailable artifacts>
Doc status: <found in repo | external doc provided with repo | external doc provided, no repo | repo-only, document unavailable>

Critical findings
- <dimension> - <evidence>. <why it matters>. Fix: <concrete next action>.

Major findings
- <dimension> - <evidence>. <why it matters>. Fix: <concrete next action>.

Minor findings
- <dimension> - <evidence>. Fix: <concrete next action>.

Low-hanging fruit
- <cheap concrete action> -> <risk reduced or decision improved>.

Good decisions to preserve
- <specific praise tied to mechanism>.

Questions for authors
- <question whose answer would change the design>, recommended default: <answer>.

Prioritized fix plan
1. <first fix and why>
2. <second fix and why>
3. <third fix and why>
```

When the audience is the doc's authors rather than a reviewing team, keep the same two parts but open the comments with good decisions to preserve, phrase findings as what to add next, and note what not to overbuild yet with the trigger for revisiting it.
