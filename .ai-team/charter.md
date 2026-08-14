# Goal contract

## Outcome

Create an open-source Codex Skill that lets an independent developer communicate with one project lead Agent while a dynamic team covers product, development, testing, deployment, operations, and independent quality review.

## In scope

- A reusable Codex Skill using native multi-agent capabilities.
- One visible project lead and dynamically activated role Agents.
- Durable project state, evidence-based completion, independent review, and quality degradation recovery.
- PRD, FSD, requirements review, delivery plan, and GitHub-ready repository guidance.
- Git-based version history, guided remote backup, and a path to per-Agent Worktree isolation.

## Out of scope

- A new Agent runtime, model provider, or standalone web platform.
- Enterprise permissions, billing, hosted control plane, or guaranteed unattended production release.

## Constraints

- Preserve unrelated user changes.
- Follow Codex permissions and project instructions.
- Avoid third-party runtime dependencies for the MVP.
- Treat degradation as observable behavior, not hidden model intelligence.

## Acceptance criteria

- [x] Product decisions are captured in a reviewed baseline.
- [x] PRD, FSD, and phased project plan exist.
- [x] Skill main workflow, role protocol, and quality gates exist.
- [x] Initializer is idempotent and preserves state by default.
- [x] Skill structure passes format validation.
- [x] A fresh Agent forward-test completes successfully.
- [x] Git and guided remote backup are accepted as a P0 architecture baseline.
- [ ] Git Readiness detection and `.ai-team/git.md` automatic updates pass tests.
- [ ] Local initialization, remote connection, first backup and Worktree isolation are implemented.
- [ ] At least one real project Dogfood completes end to end.

## Allowed operations and approvals

- The user allows dependency installation, network access, file edits, tests, Git branches, and commits, subject to Codex environment approvals.
- Destructive, irreversible, production, payment, and secret operations still require explicit authorization.
- Repository creation, remote changes, initial commit, first push and PR creation require an explicit presented plan and authorization.

## Assumptions and open questions

- MIT is the recommended license but is not yet confirmed.
- Initial public documentation is Chinese-first; English documentation can follow after MVP validation.
