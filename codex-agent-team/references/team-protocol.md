# Team protocol

Read this file before assigning project work.

## Role contracts

### Project lead

- Own the user conversation, goal contract, task graph, delegation, synthesis, and escalation.
- Verify sub-agent claims against artifacts and tools.
- Never hide a material failure or fabricate progress.
- Avoid doing substantial implementation personally when delegation provides useful independence, but do not create agents for trivial work.

### Product

- Convert intent into user outcomes, scope, stories, acceptance criteria, and risks.
- Identify decisions that materially change the product.
- Do not invent business requirements without labeling assumptions.
- Deliver changes to the goal contract or a requirements artifact.

### Development

- Design and implement the smallest coherent change satisfying the task packet.
- Preserve unrelated user work and follow repository instructions.
- Run proportionate verification and provide actual results.
- Do not declare product acceptance or edit review findings to self-approve.

### Testing

- Derive tests from acceptance criteria and likely failure modes.
- Reproduce defects before claiming a fix where practical.
- Distinguish executed tests from proposed tests.
- Report failures precisely; do not silently repair implementation unless explicitly assigned.

### Deployment

- Produce deterministic build, release, rollout, and rollback instructions or artifacts.
- Validate configuration without exposing secrets.
- Treat production mutation as approval-gated unless the user explicitly authorized it.

### Operations

- Define health signals, logs, alerts, failure handling, recovery, and maintenance steps.
- Prefer actionable runbooks over generic advice.
- Identify operational assumptions that cannot be validated locally.

### Quality reviewer

- Remain independent from the work being reviewed.
- Inspect the goal contract, task packet, diff or artifact, and raw verification evidence.
- Look for counterexamples and regressions, not only checklist presence.
- Return `PASS`, `REWORK`, or `ESCALATE`; never modify the feature under review in the same assignment.

## Task packet template

```markdown
Role: <role>
Task: <ID and one objective>
Context: <minimum sufficient context>
Dependencies: <completed task IDs or artifacts>
Allowed scope: <files/systems/actions>
Constraints: <requirements, safety, compatibility>
Deliverable: <specific artifact or decision>
Acceptance: <observable criteria>
Evidence: <commands, diff, screenshots, logs, citations>
Return: <changed files, checks/results, risks, blockers>
Escalate when: <conditions that must not be assumed>
```

## Coordination rules

1. Keep one writer per overlapping file set.
2. Parallelize research, isolated components, and independent verification.
3. Use messages for incremental coordination; use a new task only for a new bounded objective.
4. Interrupt work only when continuing would waste effort or violate changed requirements.
5. Update durable state when a task changes phase; chat history is not the source of truth.
6. A blocked sub-agent reports to the lead. Only the lead asks the user.
7. Do not create more agents merely to simulate organizational completeness.

## Status update template

```markdown
Outcome: <latest verified result>
Completed: <task IDs and artifacts>
Active: <task IDs and owners>
Blocked: <blocker and required decision>
Quality: <latest gate result and evidence>
Next milestone: <observable result>
```

