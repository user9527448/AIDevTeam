# Decision log

| Date | Decision | Context | Consequences |
|---|---|---|---|
| 2026-08-08 | Target independent developers using Codex | First users need a repeatable personal-project workflow | Optimize for low setup and one conversation |
| 2026-08-08 | Ship as a Codex Skill | Reuse native Agent and permission capabilities | No standalone runtime or UI in MVP |
| 2026-08-08 | Use dynamic roles | Fixed concurrent teams waste slots and cost | All roles exist as contracts; instances start on demand |
| 2026-08-08 | Require independent review | Producers cannot objectively grant final acceptance | Reserve or later create a separate reviewer Agent |
| 2026-08-08 | Define degradation through observable signals | Hidden model intelligence is not measurable | Alerts cite evidence and recovery attempts |
| 2026-08-11 | Make Git and guided remote backup a P0 baseline | File-only state lacks version history, task isolation and durable backup | Add Git Readiness Gate, task branches/Worktrees, commit evidence and authorized remote flow |
| 2026-08-14 | Make remote onboarding plan-first and confirmation-gated | Remote mutation can overwrite history, leak credentials, or create unsupported backup claims | Read-only planning/inspection are separate; init/connect/push require `--confirm`; non-matching history and credential URLs are refused; every first push is remotely re-verified |
