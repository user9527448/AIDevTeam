# Quality gates and degradation recovery

Read this file before milestone or final review, or when an Agent appears to lose task quality.

## Hard gates

Return `REWORK` or `ESCALATE` if any applicable hard gate fails:

- an acceptance criterion has no disposition;
- required tests, build, lint, type checks, or security checks failed;
- a completion claim conflicts with raw output;
- changes exceed the assigned scope without an approved reason;
- high-risk safety, secret, data-loss, or authorization concerns remain;
- the reviewer is the same Agent that produced the work.

If a check cannot run, document why, provide the best alternative evidence, and preserve the uncertainty as a risk. Do not report it as passed.

## Review score

Score each dimension from 0 to 2:

| Dimension | 0 | 1 | 2 |
|---|---|---|---|
| Requirement fit | violates contract | partial or ambiguous | fully matches |
| Correctness | known failure | weak evidence | strong executed evidence |
| Completeness | critical omission | minor omission | complete |
| Scope discipline | unsafe or unrelated changes | unexplained extras | minimal justified scope |
| Consistency | artifacts contradict | minor mismatch | claims match artifacts |
| Maintainability | difficult to continue | serviceable | clear and project-aligned |

Pass only with at least 10/12, no zero, and all hard gates satisfied.

## Reviewer response

```markdown
Verdict: PASS | REWORK | ESCALATE
Score: <n>/12
| Dimension | Score (0-2) | Evidence |
|---|---:|---|
| Requirement fit | | |
| Correctness | | |
| Completeness | | |
| Scope discipline | | |
| Consistency | | |
| Maintainability | | |
Hard gates: <pass/fail by gate>
Findings:
- [severity] <evidence-linked finding>
Degradation signals: <none or observed signals>
Recommended action: <smallest sufficient next action>
Residual risk: <known uncertainty>
```

## Observable degradation signals

- **Contract drift:** violates a confirmed goal, constraint, or acceptance criterion.
- **Unsupported completion:** claims success without evidence or despite failing output.
- **Repeated failure:** repeats the same root error across two attempts.
- **Context loss:** asks for known information, repeats completed work, or ignores supplied files.
- **Contradiction:** report, implementation, and test evidence disagree.
- **Scope explosion:** expands the change materially without necessity or approval.
- **No-progress loop:** produces repeated plans or explanations with no new artifact or evidence.

Do not infer degradation from brevity, writing style, disagreement, or one ordinary mistake.

## Recovery decision table

| Situation | Action |
|---|---|
| Missing constraint or context | Send a corrected minimal context packet and request one self-check |
| Task is broad or ambiguous | Split it into independently testable tasks |
| Same root error repeats | Stop the path and assign a fresh Agent |
| Two plausible outputs disagree | Ask the reviewer to compare raw evidence |
| Safety, permissions, or product goal conflict | Escalate immediately to the project lead/user |
| Two repair loops show no meaningful progress | Escalate with evidence and options |

## User alert

Tell the user only after automatic recovery is insufficient or a decision is required:

```text
Quality alert: <task> shows observable degradation.
Evidence: <specific contradiction, failure, or contract violation>.
Recovery tried: <actions and results>.
Impact: <scope, quality, schedule, or safety>.
Decision needed: <clear options, if any>.
```
