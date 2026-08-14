# Quality log

## Review policy

- Important work requires review by an Agent other than its producer.
- Passing requires at least 10/12, no zero dimension, and all hard gates satisfied.
- After two unsuccessful repair loops, escalate with evidence.

## Reviews

| Date | Task | Reviewer | Verdict | Score | Evidence | Recovery |
|---|---|---|---|---:|---|---|
| 2026-08-08 | T-005 | independent quality reviewer | REWORK | 6/12 | Initial artifact review found path, schema and test gaps | Removed overwrite mode; hardened link paths; aligned schemas; added tests |

## T-005 initial detailed review

| Dimension | Score (0-2) | Evidence |
|---|---:|---|
| Requirement fit | 1 | Task and review persistence omitted required fields |
| Correctness | 1 | Ordinary idempotency worked, but linked path safety was not proven |
| Completeness | 1 | Automated initializer tests were absent |
| Scope discipline | 0 | Linked managed paths could escape `.ai-team/` |
| Consistency | 1 | Templates differed from PRD/FSD contracts |
| Maintainability | 2 | Skill and standard-library script were readable and modular |

- Hard gates: failed required checks, scope boundary, and data safety.
- Findings: linked-path escape; overwrite mode not transactional; incomplete task/review schemas; missing tests.
- Degradation signals: specification/implementation contradiction.
- Recommended action: bounded P1 hardening and re-review.
- Recovery completed: overwrite mode removed; existing files always preserved; link/junction paths rejected; schemas completed; unit and Windows junction tests added.
- Residual risk: real-project Dogfood pending.

## T-005 final independent review

| Dimension | Score (0-2) | Evidence |
|---|---:|---|
| Requirement fit | 2 | Task schema contains all fields required by the Skill contract |
| Correctness | 2 | Initializer creates fresh state, preserves existing files, and rejects unsafe managed paths |
| Completeness | 2 | Initializer, task template, quality template, tests, and corrected instructions are present |
| Scope discipline | 2 | Fixes are confined to reviewed defects; destructive overwrite mode was removed |
| Consistency | 2 | Generated templates, Skill contract, PRD/FSD, and quality protocol agree |
| Maintainability | 2 | Preflight validation and exclusive file creation are localized and readable |

- Verdict: PASS (12/12).
- Hard gates: all pass.
- Findings: no remaining P0/P1.
- Degradation signals: none after recovery.
- Recommended action: accept MVP and proceed to real-project Dogfood.
- Residual risk: cross-client compatibility and end-to-end implementation remain to be validated.

## T-011 producer verification

- Status: independent review pending; the producer does not grant final approval.
- Automated evidence: 18 remote-onboarding tests pass using isolated local repositories and bare remotes.
- Covered boundaries: read-only plan, explicit init/connect/push confirmation, no implicit baseline commit, credential URL rejection, existing remote protection, dirty-worktree and tracked-sensitive-file rejection, unrelated-history rejection, unreachable-remote local preservation, exact remote hash verification, and upstream tracking.
- Skill evidence: official `quick_validate.py` rules pass through an in-memory YAML compatibility loader because this machine does not have the validator's optional `PyYAML` dependency.
- Residual risk: live authentication-failure messaging and non-GitHub providers still need Dogfood coverage.

## T-011 initial independent review

- Verdict: REWORK (4/12).
- P0: fetch URL, push URL and verification target could differ through `pushurl`/URL rewriting, allowing an unchecked write target and false verification.
- P1: query/fragment secrets were not rejected; pushing a movable branch name left a commit-selection race.
- P2: plan-time status did not explicitly disable optional index refresh; private security reporting guidance was absent; documentation overclaimed safety before these defects were resolved.
- Recovery: require one identical raw/effective fetch/push URL, reject query/fragment URLs, inspect and verify the actual write URL, roll back newly added rewritten remotes, push a captured commit with a fixed refspec, detect branch movement before tracking, disable optional status locks, add private-reporting guidance, and add targeted regression tests including `pushurl`, `pushInsteadOf`, and `insteadOf` cases.
- Disposition: re-review required; no release or tag before PASS.

## T-011 final independent review

| Dimension | Score (0-2) | Evidence |
|---|---:|---|
| Requirement fit | 2 | Confirmation gates and exact-target backup behavior match the Git baseline decision |
| Correctness | 2 | Raw/effective URL checks, fixed commit refspec and post-push verification close P0/P1 findings |
| Completeness | 1 | Live authentication and provider variants remain Dogfood work |
| Scope discipline | 2 | Changes remain within onboarding, release documentation and evidence state |
| Consistency | 1 | Core docs agree; release/license state remains intentionally incomplete |
| Maintainability | 2 | Guard helpers are localized and failure paths have deterministic tests |

- Verdict: PASS (10/12); no P0/P1.
- Independent checks: full diff review, all tests, rewrite-chain reproduction, fixed-refspec behavior, read-only index behavior, documentation and security-reporting consistency.
- P2 follow-up closed after review: added a moved-branch test proving remote tracking/upstream are not updated when the local branch changes after the captured commit is remotely verified.
- Evidence: 18/18 remote-onboarding tests, 31 passing tests across the full suite, one Windows symlink privilege skip, Skill validation pass, and live read-only GitHub inspection of `refs/heads/main`.
- Residual risk: real credential-helper/proxy failures, non-GitHub providers and content-based secret scanning remain Dogfood or later hardening work.
