#!/usr/bin/env python3
"""Prepare isolated Git task worktrees and validate their changed paths."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import Iterator


IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--path", type=Path, default=Path.cwd(), help="Repository root."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan = subparsers.add_parser("plan", help="Show an isolation plan without mutation.")
    add_task_arguments(plan)

    prepare = subparsers.add_parser(
        "prepare", help="Create a task branch, Worktree, and path lease."
    )
    add_task_arguments(prepare)

    validate = subparsers.add_parser(
        "validate", help="Validate a task commit against its allowed paths."
    )
    validate.add_argument("--task-id", required=True)
    validate.add_argument("--result", default="HEAD", help="Result commit to inspect.")

    subparsers.add_parser("list", help="List active task path leases.")
    return parser.parse_args()


def add_task_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--role", required=True)
    parser.add_argument("--base", default="HEAD", help="Base commit or branch.")
    parser.add_argument(
        "--allow",
        action="append",
        required=True,
        help="Allowed repository-relative path or glob; repeat as needed.",
    )


def run_git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def require_git(root: Path, *args: str) -> str:
    result = run_git(root, *args)
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip() or "Git command failed"
        raise SystemExit(message)
    return result.stdout.strip()


def repository_root(path: Path) -> Path:
    path = path.expanduser().resolve()
    if not path.is_dir():
        raise SystemExit(f"Repository directory does not exist: {path}")
    output = require_git(path, "rev-parse", "--show-toplevel")
    root = Path(output).resolve()
    if root != path:
        raise SystemExit(f"Use the repository root as --path: {root}")
    return root


def normalize_identifier(value: str, label: str) -> str:
    if not IDENTIFIER_PATTERN.fullmatch(value):
        raise SystemExit(
            f"Invalid {label}: use 1-64 letters, digits, underscores, or hyphens"
        )
    return value.lower().replace("_", "-")


def normalize_scope(value: str) -> str:
    value = value.strip().replace("\\", "/")
    if not value or value.startswith("/") or re.match(r"^[A-Za-z]:", value):
        raise SystemExit(f"Allowed path must be repository-relative: {value!r}")
    parts = PurePosixPath(value).parts
    if ".." in parts:
        raise SystemExit(f"Allowed path cannot escape the repository: {value!r}")
    normalized = str(PurePosixPath(*parts))
    return "**" if normalized in (".", "*") else normalized.rstrip("/")


def fixed_prefix(scope: str) -> str:
    parts = []
    for part in PurePosixPath(scope).parts:
        if any(character in part for character in "*?["):
            break
        parts.append(part)
    return "/".join(parts)


def scopes_overlap(left: str, right: str) -> bool:
    if left == "**" or right == "**":
        return True
    left_prefix = fixed_prefix(left)
    right_prefix = fixed_prefix(right)
    if not left_prefix or not right_prefix:
        return True
    return (
        left_prefix == right_prefix
        or left_prefix.startswith(right_prefix + "/")
        or right_prefix.startswith(left_prefix + "/")
    )


def worktree_path(root: Path, task_slug: str) -> Path:
    worktrees = root / ".worktrees"
    if worktrees.is_symlink() or (worktrees.exists() and not worktrees.is_dir()):
        raise SystemExit(f"Unsafe Worktree directory: {worktrees}")
    if worktrees.exists() and worktrees.resolve().parent != root:
        raise SystemExit(f"Worktree directory resolves outside repository: {worktrees}")
    return worktrees / task_slug


def runtime_paths(root: Path) -> tuple[Path, Path]:
    runtime = root / ".ai-team" / "runtime"
    if runtime.is_symlink() or (runtime.exists() and not runtime.is_dir()):
        raise SystemExit(f"Unsafe runtime directory: {runtime}")
    runtime.mkdir(parents=True, exist_ok=True)
    expected = root / ".ai-team" / "runtime"
    if runtime.resolve() != expected.absolute():
        raise SystemExit(f"Runtime directory resolves outside repository: {runtime}")
    return runtime / "path-leases.json", runtime / "path-leases.lock"


@contextmanager
def exclusive_lock(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        handle.seek(0)
        if handle.read(1) == b"":
            handle.seek(0)
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def load_leases(path: Path) -> dict[str, dict[str, object]]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SystemExit(f"Cannot read path leases: {error}")
    if not isinstance(data, dict):
        raise SystemExit("Path lease state must be a JSON object")
    return data


def write_leases(path: Path, leases: dict[str, dict[str, object]]) -> None:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix="leases-", suffix=".tmp", dir=path.parent, text=True
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(leases, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def build_plan(root: Path, args: argparse.Namespace) -> dict[str, object]:
    task_slug = normalize_identifier(args.task_id, "task ID")
    role_slug = normalize_identifier(args.role, "role")
    scopes = sorted({normalize_scope(item) for item in args.allow})
    base = require_git(root, "rev-parse", "--verify", f"{args.base}^{{commit}}")
    return {
        "task_id": args.task_id,
        "branch": f"agent/{task_slug}-{role_slug}",
        "worktree": str(worktree_path(root, task_slug)),
        "baseline": base,
        "allowed_paths": scopes,
        "status": "planned",
    }


def check_repository_ready(root: Path) -> None:
    status = require_git(root, "status", "--porcelain=v1", "--untracked-files=all")
    if status:
        raise SystemExit("Repository worktree must be clean before preparing a task")
    ignored = run_git(
        root,
        "check-ignore",
        "--quiet",
        "--no-index",
        ".worktrees/task-probe",
    )
    if ignored.returncode != 0:
        raise SystemExit(".worktrees/ must be ignored before preparing task Worktrees")


def reserve_lease(root: Path, plan: dict[str, object]) -> None:
    leases_path, lock_path = runtime_paths(root)
    task_id = str(plan["task_id"])
    scopes = [str(item) for item in plan["allowed_paths"]]
    with exclusive_lock(lock_path):
        leases = load_leases(leases_path)
        if task_id in leases:
            raise SystemExit(f"Task already has an active path lease: {task_id}")
        for other_task, lease in leases.items():
            other_scopes = [str(item) for item in lease.get("allowed_paths", [])]
            for scope in scopes:
                for other_scope in other_scopes:
                    if scopes_overlap(scope, other_scope):
                        raise SystemExit(
                            f"Path lease conflict: {task_id}:{scope} overlaps "
                            f"{other_task}:{other_scope}"
                        )
        leases[task_id] = plan
        write_leases(leases_path, leases)


def remove_reservation(root: Path, task_id: str) -> None:
    leases_path, lock_path = runtime_paths(root)
    with exclusive_lock(lock_path):
        leases = load_leases(leases_path)
        leases.pop(task_id, None)
        write_leases(leases_path, leases)


def prepare(root: Path, args: argparse.Namespace) -> dict[str, object]:
    check_repository_ready(root)
    plan = build_plan(root, args)
    branch = str(plan["branch"])
    destination = Path(str(plan["worktree"]))
    destination.parent.mkdir(exist_ok=True)
    if destination.parent.resolve().parent != root:
        raise SystemExit(f"Worktree directory resolves outside repository: {destination.parent}")
    if destination.exists():
        raise SystemExit(f"Worktree destination already exists: {destination}")
    if run_git(root, "show-ref", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0:
        raise SystemExit(f"Task branch already exists: {branch}")

    reserve_lease(root, plan)
    added = run_git(
        root,
        "worktree",
        "add",
        "-b",
        branch,
        str(destination),
        str(plan["baseline"]),
    )
    if added.returncode != 0:
        remove_reservation(root, str(plan["task_id"]))
        message = added.stderr.strip() or added.stdout.strip() or "Worktree creation failed"
        raise SystemExit(message)

    plan["status"] = "active"
    leases_path, lock_path = runtime_paths(root)
    with exclusive_lock(lock_path):
        leases = load_leases(leases_path)
        leases[str(plan["task_id"])] = plan
        write_leases(leases_path, leases)
    return plan


def matches_scope(path: str, scope: str) -> bool:
    if scope == "**":
        return True
    if any(character in scope for character in "*?["):
        return fnmatch.fnmatch(path, scope)
    return path == scope or path.startswith(scope.rstrip("/") + "/")


def validate(root: Path, args: argparse.Namespace) -> tuple[dict[str, object], int]:
    leases_path, _ = runtime_paths(root)
    leases = load_leases(leases_path)
    lease = leases.get(args.task_id)
    if not lease:
        raise SystemExit(f"No active path lease for task: {args.task_id}")
    baseline = str(lease["baseline"])
    result_commit = require_git(root, "rev-parse", "--verify", f"{args.result}^{{commit}}")
    changed_output = require_git(
        root, "diff", "--name-only", "--no-renames", f"{baseline}..{result_commit}"
    )
    changed = [line for line in changed_output.splitlines() if line]
    scopes = [str(item) for item in lease.get("allowed_paths", [])]
    violations = [
        path for path in changed if not any(matches_scope(path, scope) for scope in scopes)
    ]
    report = {
        "task_id": args.task_id,
        "baseline": baseline,
        "result": result_commit,
        "allowed_paths": scopes,
        "changed_paths": changed,
        "violations": violations,
        "verdict": "PASS" if not violations else "REWORK",
    }
    return report, 0 if not violations else 2


def main() -> int:
    args = parse_args()
    root = repository_root(args.path)
    if args.command == "list":
        leases_path, _ = runtime_paths(root)
        print(json.dumps(load_leases(leases_path), ensure_ascii=False, indent=2))
        return 0
    if args.command == "plan":
        result = build_plan(root, args)
    elif args.command == "prepare":
        result = prepare(root, args)
    else:
        result, exit_code = validate(root, args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return exit_code
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
