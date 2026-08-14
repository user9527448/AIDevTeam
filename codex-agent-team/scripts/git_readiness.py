#!/usr/bin/env python3
"""Inspect Git readiness without network access or repository mutation."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


SENSITIVE_PATTERNS = (
    re.compile(r"(^|/|\\)\.env($|\.)", re.IGNORECASE),
    re.compile(r"(^|/|\\)(id_rsa|id_ed25519)(\.pub)?$", re.IGNORECASE),
    re.compile(r"\.(pem|p12|pfx|key|keystore)$", re.IGNORECASE),
    re.compile(r"(^|/|\\)(credentials|secrets?)(\.|/|\\|$)", re.IGNORECASE),
)


@dataclass
class Remote:
    name: str
    fetch_url: str | None = None
    push_url: str | None = None


@dataclass
class GitReadiness:
    readiness: str
    git_available: bool
    git_version: str | None = None
    repository: bool = False
    repository_root: str | None = None
    branch: str | None = None
    detached_head: bool = False
    head: str | None = None
    working_tree: str = "unknown"
    staged: int = 0
    unstaged: int = 0
    untracked: int = 0
    upstream: str | None = None
    ahead: int | None = None
    behind: int | None = None
    remotes: list[Remote] = field(default_factory=list)
    worktrees_ignored: bool | None = None
    sensitive_candidates: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--path",
        type=Path,
        default=Path.cwd(),
        help="Project directory to inspect (default: current directory).",
    )
    parser.add_argument(
        "--git",
        default="git",
        help="Git executable name or path (default: git).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON instead of a concise summary.",
    )
    parser.add_argument(
        "--write-state",
        action="store_true",
        help="Atomically update .ai-team/git.md after inspection.",
    )
    return parser.parse_args()


def run_git(
    git_executable: str,
    project: Path,
    *args: str,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [git_executable, *args],
        cwd=project,
        check=check,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def sanitize_remote_url(value: str) -> str:
    """Remove URL credentials, query parameters, and fragments."""
    value = value.strip()
    if "://" not in value:
        return value
    parts = urlsplit(value)
    hostname = parts.hostname or ""
    if parts.port:
        hostname = f"{hostname}:{parts.port}"
    return urlunsplit((parts.scheme, hostname, parts.path, "", ""))


def parse_porcelain(output: str) -> tuple[int, int, int, list[str]]:
    staged = 0
    unstaged = 0
    untracked = 0
    paths: list[str] = []
    for line in output.splitlines():
        if len(line) < 3:
            continue
        code = line[:2]
        path = line[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        paths.append(path.strip('"'))
        if code == "??":
            untracked += 1
            continue
        if code[0] != " ":
            staged += 1
        if code[1] != " ":
            unstaged += 1
    return staged, unstaged, untracked, paths


def parse_remotes(output: str) -> list[Remote]:
    by_name: dict[str, Remote] = {}
    pattern = re.compile(r"^(\S+)\s+(.+)\s+\((fetch|push)\)$")
    for line in output.splitlines():
        match = pattern.match(line.strip())
        if not match:
            continue
        name, url, direction = match.groups()
        remote = by_name.setdefault(name, Remote(name=name))
        safe_url = sanitize_remote_url(url)
        if direction == "fetch":
            remote.fetch_url = safe_url
        else:
            remote.push_url = safe_url
    return sorted(by_name.values(), key=lambda item: item.name)


def is_sensitive(path: str) -> bool:
    normalized = path.replace("\\", "/")
    return any(pattern.search(normalized) for pattern in SENSITIVE_PATTERNS)


def resolve_git_executable(value: str) -> str | None:
    candidate = Path(value)
    if candidate.parent != Path(".") or candidate.is_absolute():
        return str(candidate) if candidate.is_file() else None
    return shutil.which(value)


def inspect(project: Path, git_value: str) -> GitReadiness:
    project = project.expanduser().resolve()
    if not project.is_dir():
        raise SystemExit(f"Project directory does not exist: {project}")

    git_executable = resolve_git_executable(git_value)
    if not git_executable:
        return GitReadiness(readiness="GIT_UNAVAILABLE", git_available=False)

    version_result = run_git(git_executable, project, "--version")
    result = GitReadiness(
        readiness="NOT_REPOSITORY",
        git_available=True,
        git_version=version_result.stdout.strip() or None,
    )

    inside = run_git(git_executable, project, "rev-parse", "--is-inside-work-tree")
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        return result

    result.repository = True
    root = run_git(git_executable, project, "rev-parse", "--show-toplevel")
    result.repository_root = root.stdout.strip() or str(project)

    branch = run_git(git_executable, project, "symbolic-ref", "--quiet", "--short", "HEAD")
    if branch.returncode == 0:
        result.branch = branch.stdout.strip() or None
    else:
        result.detached_head = True

    head = run_git(git_executable, project, "rev-parse", "--verify", "HEAD")
    if head.returncode == 0:
        result.head = head.stdout.strip() or None

    status = run_git(
        git_executable,
        project,
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
    )
    staged, unstaged, untracked, changed_paths = parse_porcelain(status.stdout)
    result.staged = staged
    result.unstaged = unstaged
    result.untracked = untracked
    result.working_tree = "clean" if not changed_paths else "dirty"
    result.sensitive_candidates = sorted(
        {path for path in changed_paths if is_sensitive(path)}
    )

    remotes = run_git(git_executable, project, "remote", "-v")
    result.remotes = parse_remotes(remotes.stdout)

    upstream = run_git(
        git_executable,
        project,
        "rev-parse",
        "--abbrev-ref",
        "--symbolic-full-name",
        "@{upstream}",
    )
    if upstream.returncode == 0:
        result.upstream = upstream.stdout.strip() or None
        divergence = run_git(
            git_executable,
            project,
            "rev-list",
            "--left-right",
            "--count",
            "HEAD...@{upstream}",
        )
        if divergence.returncode == 0:
            values = divergence.stdout.split()
            if len(values) == 2:
                result.ahead, result.behind = map(int, values)

    ignored = run_git(
        git_executable,
        project,
        "check-ignore",
        "--quiet",
        "--no-index",
        ".worktrees/readiness-probe",
    )
    result.worktrees_ignored = ignored.returncode == 0

    if result.detached_head:
        result.readiness = "DETACHED_HEAD"
    elif result.head is None:
        result.readiness = "UNBORN_REPOSITORY"
    elif result.sensitive_candidates:
        result.readiness = "SENSITIVE_FILES_REVIEW"
    elif result.working_tree == "dirty":
        result.readiness = "DIRTY_WORKTREE"
    elif not result.remotes:
        result.readiness = "READY_LOCAL"
    elif result.upstream is None:
        result.readiness = "REMOTE_PENDING"
    elif result.ahead:
        result.readiness = "REMOTE_PENDING"
    else:
        result.readiness = "READY_REMOTE_CACHED"
    return result


def render_markdown(result: GitReadiness) -> str:
    remotes = ", ".join(
        f"{item.name}={item.fetch_url or item.push_url or 'unknown'}"
        for item in result.remotes
    ) or "none"
    sensitive = ", ".join(result.sensitive_candidates) or "none"
    return f"""# Git status

- Readiness: {result.readiness}
- Git available: {str(result.git_available).lower()}
- Git version: {result.git_version or 'unknown'}
- Repository: {str(result.repository).lower()}
- Repository root: {result.repository_root or 'none'}
- Current branch: {result.branch or 'none'}
- Detached HEAD: {str(result.detached_head).lower()}
- HEAD: {result.head or 'none'}
- Working tree: {result.working_tree}
- Changes: staged={result.staged}, unstaged={result.unstaged}, untracked={result.untracked}
- Worktrees ignored: {str(result.worktrees_ignored).lower() if result.worktrees_ignored is not None else 'unknown'}
- Remote: {remotes}
- Upstream: {result.upstream or 'none'}
- Divergence: ahead={result.ahead if result.ahead is not None else 'unknown'}, behind={result.behind if result.behind is not None else 'unknown'}
- Sensitive candidates: {sensitive}
- Last verified backup commit: none
- Backup status: {'TRACKING_MATCH_UNVERIFIED' if result.readiness == 'READY_REMOTE_CACHED' else 'NOT_VERIFIED'}

## Safety notes

- This status was produced using local, read-only Git commands; no fetch or network call was made.
- Do not store credentials, tokens, passwords, or private keys here.
- Do not silently stash or commit user changes.
- Confirm repository creation, remote changes, first push, and pull request creation with the user.
- Do not automatically push or merge the default branch.

## Task versions

| Task | Branch | Worktree | Baseline commit | Result commit | Review | Integration | Remote backup |
|---|---|---|---|---|---|---|---|
"""


def reject_linked_path(path: Path) -> None:
    if path.is_symlink():
        raise SystemExit(f"Refusing linked state path: {path}")
    if path.exists() and not path.is_file():
        raise SystemExit(f"State path is not a regular file: {path}")


def same_path(left: Path, right: Path) -> bool:
    return os.path.normcase(str(left)) == os.path.normcase(str(right))


def write_state(project: Path, result: GitReadiness) -> Path:
    team_root = project / ".ai-team"
    expected_team_root = team_root.absolute()
    if team_root.is_symlink() or (
        team_root.exists() and not same_path(team_root.resolve(), expected_team_root)
    ):
        raise SystemExit(f"Unsafe team state directory: {team_root}")
    if team_root.exists() and not team_root.is_dir():
        raise SystemExit(f"Unsafe team state directory: {team_root}")
    team_root.mkdir(exist_ok=True)
    if not same_path(team_root.resolve(), expected_team_root):
        raise SystemExit(f"Unsafe team state directory: {team_root}")
    target = team_root / "git.md"
    reject_linked_path(target)

    descriptor, temporary_name = tempfile.mkstemp(
        prefix="git-",
        suffix=".tmp",
        dir=team_root,
        text=True,
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(render_markdown(result))
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            temporary.unlink()
    return target


def main() -> int:
    args = parse_args()
    project = args.path.expanduser().resolve()
    result = inspect(project, args.git)
    if args.write_state:
        write_state(project, result)
    if args.json:
        print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    else:
        print(f"Readiness: {result.readiness}")
        print(f"Repository: {result.repository}")
        print(f"Branch: {result.branch or 'none'}")
        print(f"Working tree: {result.working_tree}")
        print(f"Remotes: {len(result.remotes)}")
        if result.sensitive_candidates:
            print("Sensitive candidates: " + ", ".join(result.sensitive_candidates))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
