#!/usr/bin/env python3
"""Initialize durable Codex Agent Team state in a project directory."""

from __future__ import annotations

import argparse
import os
from pathlib import Path


FILES = {
    "config.yaml": """version: 1
mode: dynamic
review_required: true
review_pass_score: 10
review_max_score: 12
max_rework_loops: 2
user_language: auto
version_control: required_for_code
remote_backup: guided
""",
    "charter.md": """# Goal contract

## Outcome

<!-- What observable user outcome must be achieved? -->

## In scope

- TBD

## Out of scope

- TBD

## Constraints

- Preserve unrelated user changes.
- Follow Codex permissions and project instructions.

## Acceptance criteria

- [ ] TBD

## Allowed operations and approvals

<!-- Record granted autonomy and actions that still require approval. -->

## Assumptions and open questions

- TBD
""",
    "tasks.md": """# Task graph

| ID | Task | Role | Dependencies | Context/input | Allowed scope | Status | Artifact | Acceptance | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| T-001 | Define the first executable task | project lead | none | User request and repository state | `.ai-team/` | BACKLOG | TBD | Observable criteria documented | TBD |

Statuses: `BACKLOG`, `READY`, `IN_PROGRESS`, `IN_REVIEW`, `REWORK`, `BLOCKED`, `DONE`.
""",
    "status.md": """# Team status

- Phase: DISCOVERY
- Outcome: Team state initialized; goal contract pending.
- Completed: Initialization.
- Active: Goal discovery.
- Blocked: None.
- Quality: Not reviewed.
- Next milestone: Approved goal contract and executable task graph.
""",
    "decisions.md": """# Decision log

| Date | Decision | Context | Consequences |
|---|---|---|---|
""",
    "git.md": """# Git status

- Readiness: NOT_CHECKED
- Repository: unknown
- Current branch: unknown
- HEAD: unknown
- Working tree: unknown
- Remote: unknown
- Remote visibility: unknown
- Last verified backup commit: none
- Backup status: NOT_CONFIGURED

## Safety notes

- Do not store credentials, tokens, passwords, or private keys here.
- Do not silently stash or commit user changes.
- Confirm repository creation, remote changes, first push, and pull request creation with the user.
- Do not automatically push or merge the default branch.

## Task versions

| Task | Branch | Worktree | Baseline commit | Result commit | Review | Integration | Remote backup |
|---|---|---|---|---|---|---|---|
""",
    "quality.md": """# Quality log

## Review policy

- Important work requires review by an Agent other than its producer.
- Passing requires at least 10/12, no zero dimension, and all hard gates satisfied.
- After two unsuccessful repair loops, escalate with evidence.

## Reviews

| Date | Task | Reviewer | Verdict | Score | Evidence | Recovery |
|---|---|---|---|---:|---|---|

## Detailed review template

| Dimension | Score (0-2) | Evidence |
|---|---:|---|
| Requirement fit | | |
| Correctness | | |
| Completeness | | |
| Scope discipline | | |
| Consistency | | |
| Maintainability | | |

- Hard gates:
- Findings:
- Degradation signals:
- Recommended action:
- Residual risk:
""",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--path",
        type=Path,
        default=Path.cwd(),
        help="Project root to initialize (default: current directory).",
    )
    return parser.parse_args()


def same_path(left: Path, right: Path) -> bool:
    """Compare normalized absolute paths without following the right operand again."""
    return os.path.normcase(str(left)) == os.path.normcase(str(right))


def reject_link_or_junction(path: Path, expected_absolute: Path) -> None:
    """Refuse managed paths that resolve somewhere other than their lexical location."""
    if path.is_symlink():
        resolved = path.resolve(strict=False)
        raise SystemExit(f"Refusing linked managed path: {path} -> {resolved}")
    if path.exists():
        resolved = path.resolve()
        if not same_path(resolved, expected_absolute):
            raise SystemExit(f"Refusing linked managed path: {path} -> {resolved}")


def main() -> int:
    args = parse_args()
    project_root = args.path.expanduser().resolve()
    if not project_root.exists() or not project_root.is_dir():
        raise SystemExit(f"Project directory does not exist: {project_root}")

    team_root = project_root / ".ai-team"
    expected_team_root = team_root.absolute()
    reject_link_or_junction(team_root, expected_team_root)
    if team_root.exists() and not team_root.is_dir():
        raise SystemExit(f"Managed state path is not a directory: {team_root}")

    managed_directories = [team_root / name for name in ("handoffs", "reports")]
    managed_targets = [team_root / name for name in FILES]

    # Preflight every existing managed path before creating or writing anything.
    for directory in managed_directories:
        reject_link_or_junction(directory, directory.absolute())
        if directory.exists() and not directory.is_dir():
            raise SystemExit(f"Managed state path is not a directory: {directory}")
    for target in managed_targets:
        reject_link_or_junction(target, target.absolute())
        if target.exists() and not target.is_file():
            raise SystemExit(f"Managed state path is not a regular file: {target}")

    team_root.mkdir(exist_ok=True)
    reject_link_or_junction(team_root, expected_team_root)

    for directory in managed_directories:
        directory.mkdir(exist_ok=True)
        reject_link_or_junction(directory, directory.absolute())

    created: list[str] = []
    preserved: list[str] = []

    for relative_path, content in FILES.items():
        target = team_root / relative_path
        reject_link_or_junction(target, target.absolute())
        if target.exists():
            preserved.append(relative_path)
            continue
        with target.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        created.append(relative_path)

    print(f"Agent team state: {team_root}")
    if created:
        print("Created: " + ", ".join(created))
    if preserved:
        print("Preserved: " + ", ".join(preserved))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
