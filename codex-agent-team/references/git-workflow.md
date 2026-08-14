# Git workflow

Read this file before any code-writing task, repository initialization, remote mutation, push, or pull request.

## Git Readiness Gate

Inspect without mutation:

1. Git executable availability.
2. Whether the project is a Git work tree.
3. Current branch, HEAD, and detached state.
4. Staged, unstaged, untracked, and ignored files.
5. Existing user changes that must be protected.
6. Ignore coverage for secrets, build artifacts, and `.worktrees/`.
7. Remotes, URLs, tracking branches, and last known backup commit.

Update `.ai-team/git.md` with facts and uncertainty. Do not record credentials.

Run the bundled detector:

```text
python <skill-dir>/scripts/git_readiness.py --path <project-root> --json
python <skill-dir>/scripts/git_readiness.py --path <project-root> --write-state
```

The first command is read-only. Use `--write-state` only when the durable status record should be refreshed.

## Onboard local Git

If no repository exists:

1. Explain that Git provides task isolation, reviewable versions, rollback, and remote backup.
2. Show the exact intended initialization and baseline files.
3. Ask for confirmation before `git init` or the initial commit.
4. Inspect likely secrets and ignore rules before staging.
5. Never silently stash, stage, or commit existing user changes.

Planning may continue without Git. Do not run parallel code writers without isolated version control.

Build a local-only plan first:

```text
python <skill-dir>/scripts/git_remote.py --path <project-root> plan --remote-url <remote-url>
```

After explicit approval, initialize only the repository metadata:

```text
python <skill-dir>/scripts/git_remote.py --path <project-root> init --branch main --confirm
```

This command never stages or commits files. Inspect ignore rules, sensitive candidates, and the exact baseline file list before separately asking approval for the baseline commit.

## Connect a remote

Offer either an existing remote URL or creation through an available GitHub capability. Before mutation, confirm:

- provider and owner;
- repository name;
- public/private visibility;
- remote name and URL;
- local branch and commit to push;
- whether the remote is empty.

Fetch and compare when the remote has history. Stop on unrelated history, unexpected default branches, authentication failure, or non-fast-forward updates. Never default to force push.

Use the bundled helper in this order:

```text
python <skill-dir>/scripts/git_remote.py --path <project-root> inspect-remote --remote-url <remote-url>
python <skill-dir>/scripts/git_remote.py --path <project-root> connect --remote-url <remote-url> --confirm
python <skill-dir>/scripts/git_remote.py --path <project-root> first-push --confirm
```

`inspect-remote` is read-only. `connect` refuses to replace a differently or multiply configured remote. `first-push` requires a clean attached branch, no tracked sensitive-path candidates, one identical effective fetch/push URL, and an empty remote or a remote branch that already equals local `HEAD`. It pushes the captured commit through a fixed refspec, never force-pushes, and verifies that exact commit against the actual write URL before recording tracking state.

## Isolate task writes

Use:

```text
integration/<goal-id>
agent/<task-id>-<role>
.worktrees/<task-id>/
```

Add `.worktrees/` to `.gitignore`. Give each parallel writer a separate Worktree and non-overlapping allowed paths. Record the lease in `.ai-team/tasks.md`.

Plan or prepare an isolated task with:

```text
python <skill-dir>/scripts/git_task.py --path <project-root> plan --task-id T-101 --role development --allow "src/api/**"
python <skill-dir>/scripts/git_task.py --path <project-root> prepare --task-id T-101 --role development --allow "src/api/**"
```

Before integration, validate the result branch or commit:

```text
python <skill-dir>/scripts/git_task.py --path <project-root> validate --task-id T-101 --result agent/t-101-development
```

Before accepting a task:

1. inspect the result commit and diff from its baseline;
2. reject changes outside allowed paths;
3. verify tests against the result commit;
4. use a different Agent for quality review;
5. merge only reviewed commits into the integration branch;
6. run integration checks before remote backup or PR creation.

The reviewer is read-only and reviews a specific commit. The project lead owns merges and remote operations.

## Commit and backup evidence

Use commit messages shaped as:

```text
ait/<task-id>: <imperative summary>
```

Record baseline commit, result commit, changed files, checks, reviewer verdict, integration commit, PR, and backup status. Use `REMOTE_PENDING` when the remote is unavailable; do not claim backup until the expected commit is confirmed remotely.

## Approval and rollback

- Read-only Git inspection is automatic.
- Request confirmation for repository initialization, baseline commit, remote creation or change, first push, and PR creation.
- Do not automatically push or merge the default branch.
- Do not delete remotes, remote branches, repositories, or rewrite history without separate explicit authorization.
- Prefer revert commits for published rollback. Preserve local commits when remote operations fail.
