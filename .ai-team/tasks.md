# Task graph

| ID | Task | Role | Dependencies | Context/input | Allowed scope | Status | Artifact | Acceptance | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| T-001 | Confirm product scope and requirements | product | none | User clarification | `docs/` | DONE | `docs/01-requirements-review.md` | Core decisions explicit | Reviewed decisions |
| T-002 | Produce PRD | product | T-001 | Requirements review | `docs/02-PRD.md` | DONE | `docs/02-PRD.md` | Scope, requirements, metrics, risks | PRD sections and acceptance table |
| T-003 | Produce FSD | development | T-001 | PRD and Skill constraints | `docs/03-FSD.md` | DONE | `docs/03-FSD.md` | Architecture, state, quality and tests specified | FSD baseline |
| T-004 | Produce delivery plan | project lead | T-001 | PRD/FSD | `docs/04-project-plan.md` | DONE | `docs/04-project-plan.md` | Phases, milestones and exits defined | Plan baseline |
| T-005 | Implement Skill MVP | development | T-002,T-003 | Product and technical baseline | `codex-agent-team/`,`tests/`,`README.md` | DONE | `codex-agent-team/` | Skill validates; initializer safe and idempotent | Format validation; 4 unit tests pass, 1 privilege skip; junction smoke passes; independent review 12/12 |
| T-006 | Forward-test Skill with a fresh Agent | quality reviewer | T-005 | Isolated todo-app planning prompt | Forward-test directory only | DONE | Isolated `.ai-team/` | Contract/task graph only; no app code; repeat init safe | 6 files, 9 task packets, planning boundary and smoke checks pass |
| T-007 | Dogfood on a real project | testing | T-006,T-008 | Release candidate | Separate real project | READY | Dogfood report | End-to-end implementation and review passes | Pending |
| T-008 | Independently review Skill MVP | quality reviewer | T-005 | Current Skill, PRD, FSD and test evidence | Read-only review | DONE | `.ai-team/quality.md` | Score >=10/12, no zero, hard gates pass | PASS 12/12; all hard gates pass; no P0/P1 findings |
| T-009 | Define Git and remote backup baseline | product/architecture | T-008 | User-approved change direction | `docs/`,`codex-agent-team/`,`.ai-team/` | DONE | Change request, ADR, updated specifications | Git is P0; approval and rollback boundaries explicit | `docs/05-change-request-git-baseline.md`, `docs/adr/ADR-001-git-version-control.md` |
| T-010 | Implement Git Readiness and state detection | development | T-009 | ADR-001 and current non-Git workspace | Git helper, state template and tests | DONE | Deterministic Git detection workflow | No network/mutation during default detection; URL credentials redacted; state write explicit | 5 Git readiness tests pass |
| T-011 | Implement local/remote onboarding | development/testing | T-010 | Git Readiness result | Git setup workflow and tests | BLOCKED | Guided init, remote connection and first backup | External writes require confirmation; failure preserves local state | Local baseline complete; waiting for user remote URL |
| T-012 | Implement task branches and Worktrees | development/testing | T-010 | Git repository baseline | Git task isolation workflow and tests | DONE | Per-task branch, Worktree, path lease and diff validation | Parallel writers cannot share working tree; overlapping leases blocked; out-of-scope diff rejected | 4 Worktree/path tests pass |
| T-013 | Establish this project's local Git baseline | project lead | T-010 | Clean project files and configured Git identity | Repository root | DONE | Local `main` and baseline commit | No sensitive candidates; tests pass; no remote mutation | `018082721a9baade0a05b60feef8287a8b16d4df` |

Statuses: `BACKLOG`, `READY`, `IN_PROGRESS`, `IN_REVIEW`, `REWORK`, `BLOCKED`, `DONE`.
