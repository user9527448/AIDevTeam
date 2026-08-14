#!/usr/bin/env python3
"""Safely plan, connect, inspect, and perform a first Git remote backup."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
BRANCH_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,127}$")
SCP_REMOTE_PATTERN = re.compile(
    r"^[A-Za-z0-9._-]+@[A-Za-z0-9.-]+:[^\s]+$"
)
SENSITIVE_PATH_PATTERNS = (
    re.compile(r"(^|/)\.env($|\.)", re.IGNORECASE),
    re.compile(r"(^|/)(id_rsa|id_ed25519)(\.pub)?$", re.IGNORECASE),
    re.compile(r"\.(pem|p12|pfx|key|keystore)$", re.IGNORECASE),
    re.compile(r"(^|/)(credentials|secrets?)(\.|/|$)", re.IGNORECASE),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", type=Path, default=Path.cwd())
    parser.add_argument("--git", default="git", help="Git executable name or path.")
    parser.add_argument(
        "--timeout", type=int, default=30, help="Network command timeout in seconds."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan = subparsers.add_parser("plan", help="Build a local-only onboarding plan.")
    plan.add_argument("--remote-url")
    plan.add_argument("--remote-name", default="origin")
    plan.add_argument("--branch", default="main")

    initialize = subparsers.add_parser(
        "init", help="Initialize Git without staging or committing files."
    )
    initialize.add_argument("--branch", default="main")
    initialize.add_argument("--confirm", action="store_true")

    inspect_remote = subparsers.add_parser(
        "inspect-remote", help="Read remote refs without changing local state."
    )
    inspect_remote.add_argument("--remote-url", required=True)

    connect = subparsers.add_parser("connect", help="Add a named Git remote.")
    connect.add_argument("--remote-url", required=True)
    connect.add_argument("--remote-name", default="origin")
    connect.add_argument("--confirm", action="store_true")

    first_push = subparsers.add_parser(
        "first-push", help="Push a clean branch only to an empty or matching remote."
    )
    first_push.add_argument("--remote-name", default="origin")
    first_push.add_argument("--confirm", action="store_true")
    return parser.parse_args()


def resolve_git(value: str) -> str:
    candidate = Path(value)
    if candidate.is_absolute() or candidate.parent != Path("."):
        if candidate.is_file():
            return str(candidate)
    else:
        resolved = shutil.which(value)
        if resolved:
            return resolved
    raise SystemExit(f"Git executable not found: {value}")


def run_git(
    git_executable: str,
    project: Path,
    *args: str,
    timeout: int | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            [git_executable, *args],
            cwd=project,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        raise SystemExit(f"Git command timed out after {timeout} seconds") from None


def require_git(
    git_executable: str,
    project: Path,
    *args: str,
    timeout: int | None = None,
) -> str:
    result = run_git(git_executable, project, *args, timeout=timeout)
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip() or "Git command failed"
        raise SystemExit(message)
    return result.stdout.strip()


def project_directory(path: Path) -> Path:
    project = path.expanduser().resolve()
    if not project.is_dir():
        raise SystemExit(f"Project directory does not exist: {project}")
    return project


def repository_root(project: Path, git_executable: str) -> Path:
    output = require_git(git_executable, project, "rev-parse", "--show-toplevel")
    root = Path(output).resolve()
    if root != project:
        raise SystemExit(f"Use the repository root as --path: {root}")
    return root


def is_repository(project: Path, git_executable: str) -> bool:
    result = run_git(git_executable, project, "rev-parse", "--is-inside-work-tree")
    return result.returncode == 0 and result.stdout.strip() == "true"


def validate_name(value: str, label: str) -> str:
    if not NAME_PATTERN.fullmatch(value):
        raise SystemExit(f"Invalid {label}: {value!r}")
    return value


def validate_branch(value: str) -> str:
    if not BRANCH_PATTERN.fullmatch(value) or ".." in value or value.endswith("/"):
        raise SystemExit(f"Invalid branch name: {value!r}")
    return value


def validate_remote(value: str) -> str:
    value = value.strip()
    if not value or any(character.isspace() for character in value):
        raise SystemExit("Remote URL/path cannot be empty or contain whitespace")
    if SCP_REMOTE_PATTERN.fullmatch(value):
        return value
    if "://" in value:
        parts = urlsplit(value)
        if parts.scheme not in {"https", "ssh", "file"}:
            raise SystemExit("Remote must use HTTPS, SSH, SCP-style SSH, or file://")
        if parts.password or (parts.scheme == "https" and parts.username):
            raise SystemExit("Remote URL must not contain credentials")
        if parts.query or parts.fragment:
            raise SystemExit("Remote URL must not contain query parameters or fragments")
        if parts.scheme != "file" and not parts.hostname:
            raise SystemExit("Remote URL must include a hostname")
        if not parts.path:
            raise SystemExit("Remote URL must include a repository path")
        return value
    if Path(value).is_absolute():
        return value
    raise SystemExit("Remote must be an absolute path or a supported Git URL")


def sanitize_remote(value: str) -> str:
    if "://" not in value:
        return value
    parts = urlsplit(value)
    hostname = parts.hostname or ""
    if parts.port:
        hostname = f"{hostname}:{parts.port}"
    if parts.scheme == "ssh" and parts.username:
        hostname = f"{parts.username}@{hostname}"
    return urlunsplit((parts.scheme, hostname, parts.path, "", ""))


def is_sensitive_path(value: str) -> bool:
    normalized = value.replace("\\", "/")
    if normalized.lower().endswith("/.env.example") or normalized.lower() == ".env.example":
        return False
    return any(pattern.search(normalized) for pattern in SENSITIVE_PATH_PATTERNS)


def current_branch(project: Path, git_executable: str) -> str:
    branch = require_git(
        git_executable, project, "symbolic-ref", "--quiet", "--short", "HEAD"
    )
    return validate_branch(branch)


def remote_refs(
    project: Path, git_executable: str, locator: str, timeout: int
) -> list[dict[str, str]]:
    output = require_git(
        git_executable,
        project,
        "-c",
        "credential.interactive=never",
        "-c",
        "http.maxRequests=1",
        "ls-remote",
        "--heads",
        "--tags",
        locator,
        timeout=timeout,
    )
    refs: list[dict[str, str]] = []
    for line in output.splitlines():
        fields = line.split(maxsplit=1)
        if len(fields) == 2:
            refs.append({"commit": fields[0], "ref": fields[1]})
    return refs


def configured_remote_urls(
    project: Path, git_executable: str, name: str
) -> dict[str, list[str]]:
    raw_fetch_result = run_git(
        git_executable, project, "config", "--get-all", f"remote.{name}.url"
    )
    if raw_fetch_result.returncode != 0:
        raise SystemExit(f"Remote {name} has no configured fetch URL")
    raw_fetch = [line for line in raw_fetch_result.stdout.splitlines() if line]
    raw_push_result = run_git(
        git_executable, project, "config", "--get-all", f"remote.{name}.pushurl"
    )
    raw_push = [line for line in raw_push_result.stdout.splitlines() if line]
    if not raw_push:
        raw_push = list(raw_fetch)
    effective_fetch_output = require_git(
        git_executable, project, "remote", "get-url", "--all", name
    )
    effective_push_output = require_git(
        git_executable, project, "remote", "get-url", "--push", "--all", name
    )
    return {
        "raw_fetch": raw_fetch,
        "raw_push": raw_push,
        "effective_fetch": [
            line for line in effective_fetch_output.splitlines() if line
        ],
        "effective_push": [
            line for line in effective_push_output.splitlines() if line
        ],
    }


def require_single_write_target(
    project: Path, git_executable: str, name: str
) -> str:
    urls = configured_remote_urls(project, git_executable, name)
    if any(len(values) != 1 for values in urls.values()):
        raise SystemExit(
            f"Remote {name} must have exactly one raw/effective fetch and push URL"
        )
    unique_urls = {
        validate_remote(values[0]) for values in urls.values()
    }
    if len(unique_urls) != 1:
        raise SystemExit(
            f"Remote {name} raw/effective fetch and push targets differ; "
            "refusing external write"
        )
    return unique_urls.pop()


def local_snapshot(project: Path, git_executable: str) -> dict[str, object]:
    repository = is_repository(project, git_executable)
    result: dict[str, object] = {"project": str(project), "repository": repository}
    if not repository:
        return result
    root = repository_root(project, git_executable)
    status = require_git(
        git_executable,
        root,
        "--no-optional-locks",
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
    )
    branch_result = run_git(
        git_executable, root, "symbolic-ref", "--quiet", "--short", "HEAD"
    )
    head_result = run_git(git_executable, root, "rev-parse", "--verify", "HEAD")
    result.update(
        {
            "branch": branch_result.stdout.strip() or None,
            "head": head_result.stdout.strip() if head_result.returncode == 0 else None,
            "working_tree": "clean" if not status else "dirty",
        }
    )
    return result


def plan(project: Path, git_executable: str, args: argparse.Namespace) -> dict[str, object]:
    validate_name(args.remote_name, "remote name")
    validate_branch(args.branch)
    remote = validate_remote(args.remote_url) if args.remote_url else None
    snapshot = local_snapshot(project, git_executable)
    actions: list[str] = []
    if not snapshot["repository"]:
        actions.append(f"initialize Git on branch {args.branch}")
        actions.append("review ignore rules and exact baseline files")
        actions.append("create the baseline commit only after separate approval")
    if remote:
        actions.extend(
            [
                "inspect remote refs without mutation",
                f"connect {args.remote_name} to {sanitize_remote(remote)}",
                "push only when the remote is empty or already matches local HEAD",
                "verify the expected commit through a fresh remote read",
            ]
        )
    snapshot.update(
        {
            "remote_name": args.remote_name,
            "remote_url": sanitize_remote(remote) if remote else None,
            "network_checked": False,
            "mutated": False,
            "requires_confirmation": True,
            "actions": actions,
        }
    )
    return snapshot


def initialize(
    project: Path, git_executable: str, args: argparse.Namespace
) -> dict[str, object]:
    branch = validate_branch(args.branch)
    if is_repository(project, git_executable):
        result = local_snapshot(project, git_executable)
        result.update({"status": "already_repository", "mutated": False})
        return result
    if not args.confirm:
        raise SystemExit("Initialization requires --confirm; no files were changed")
    require_git(git_executable, project, "init", "-b", branch)
    return {
        "status": "initialized",
        "project": str(project),
        "branch": branch,
        "staged": False,
        "committed": False,
        "mutated": True,
    }


def inspect_remote(
    project: Path, git_executable: str, args: argparse.Namespace
) -> dict[str, object]:
    remote = validate_remote(args.remote_url)
    refs = remote_refs(project, git_executable, remote, args.timeout)
    return {
        "remote_url": sanitize_remote(remote),
        "empty": not refs,
        "refs": refs,
        "mutated": False,
    }


def connect(
    project: Path, git_executable: str, args: argparse.Namespace
) -> dict[str, object]:
    root = repository_root(project, git_executable)
    name = validate_name(args.remote_name, "remote name")
    remote = validate_remote(args.remote_url)
    existing = run_git(git_executable, root, "remote", "get-url", name)
    if existing.returncode == 0:
        urls = configured_remote_urls(root, git_executable, name)
        if any(values != [remote] for values in urls.values()):
            raise SystemExit(
                f"Remote {name} already exists with different or multiple URLs; "
                "refusing to replace it"
            )
        return {
            "status": "already_connected",
            "remote_name": name,
            "remote_url": sanitize_remote(remote),
            "mutated": False,
        }
    if not args.confirm:
        raise SystemExit("Remote connection requires --confirm; no files were changed")
    require_git(git_executable, root, "remote", "add", name, remote)
    try:
        actual = require_single_write_target(root, git_executable, name)
        if actual != remote:
            raise SystemExit("Configured remote does not resolve to the approved URL")
    except SystemExit as error:
        removed = run_git(git_executable, root, "remote", "remove", name)
        rollback = "connection rolled back" if removed.returncode == 0 else "rollback failed"
        raise SystemExit(f"Unsafe remote configuration ({rollback}): {error}") from None
    return {
        "status": "connected",
        "remote_name": name,
        "remote_url": sanitize_remote(remote),
        "mutated": True,
    }


def first_push(
    project: Path, git_executable: str, args: argparse.Namespace
) -> dict[str, object]:
    root = repository_root(project, git_executable)
    name = validate_name(args.remote_name, "remote name")
    if not args.confirm:
        raise SystemExit("First push requires --confirm; no remote change was attempted")
    status = require_git(
        git_executable,
        root,
        "--no-optional-locks",
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
    )
    if status:
        raise SystemExit("Repository worktree must be clean before first push")
    tracked = require_git(git_executable, root, "ls-files", "-z")
    sensitive = sorted(
        path for path in tracked.split("\0") if path and is_sensitive_path(path)
    )
    if sensitive:
        raise SystemExit(
            "Potential sensitive files are tracked; review before pushing: "
            + ", ".join(sensitive)
        )
    branch = current_branch(root, git_executable)
    head = require_git(git_executable, root, "rev-parse", "--verify", "HEAD")
    remote = require_single_write_target(root, git_executable, name)
    refs = remote_refs(root, git_executable, remote, args.timeout)
    target_ref = f"refs/heads/{branch}"
    target = next((item for item in refs if item["ref"] == target_ref), None)
    if refs and (target is None or target["commit"] != head):
        raise SystemExit(
            "Remote contains history that does not exactly match local HEAD; "
            "fetch and review before pushing"
        )
    already_present = bool(target and target["commit"] == head)
    require_git(
        git_executable,
        root,
        "-c",
        "credential.interactive=never",
        "-c",
        "http.maxRequests=1",
        "push",
        "--set-upstream",
        remote,
        f"{head}:refs/heads/{branch}",
        timeout=args.timeout,
    )
    verified_refs = remote_refs(root, git_executable, remote, args.timeout)
    verified = next(
        (item for item in verified_refs if item["ref"] == target_ref), None
    )
    if not verified or verified["commit"] != head:
        raise SystemExit("Push returned, but the expected commit could not be verified")
    current_head = require_git(
        git_executable, root, "rev-parse", "--verify", f"refs/heads/{branch}"
    )
    if current_head != head:
        raise SystemExit(
            f"Commit {head} was verified remotely, but local branch {branch} moved; "
            "tracking was not updated"
        )
    require_git(
        git_executable, root, "update-ref", f"refs/remotes/{name}/{branch}", head
    )
    require_git(
        git_executable,
        root,
        "branch",
        "--set-upstream-to",
        f"{name}/{branch}",
        branch,
    )
    return {
        "status": "tracking_confirmed" if already_present else "backed_up",
        "remote_name": name,
        "remote_url": sanitize_remote(remote),
        "branch": branch,
        "commit": head,
        "verified": True,
        "mutated": True,
    }


def main() -> int:
    args = parse_args()
    project = project_directory(args.path)
    git_executable = resolve_git(args.git)
    if args.command == "plan":
        result = plan(project, git_executable, args)
    elif args.command == "init":
        result = initialize(project, git_executable, args)
    elif args.command == "inspect-remote":
        result = inspect_remote(project, git_executable, args)
    elif args.command == "connect":
        result = connect(project, git_executable, args)
    else:
        result = first_push(project, git_executable, args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
