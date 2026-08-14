from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "codex-agent-team" / "scripts" / "git_task.py"


def git(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=project,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def run_script(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--path", str(project), *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def init_repository(project: Path) -> None:
    git(project, "init", "-b", "main")
    git(project, "config", "user.name", "Test User")
    git(project, "config", "user.email", "test@example.invalid")
    (project / ".gitignore").write_text(
        ".worktrees/\n.ai-team/runtime/\n", encoding="utf-8"
    )
    (project / "README.md").write_text("# Test\n", encoding="utf-8")
    (project / "src").mkdir()
    (project / "src" / "base.py").write_text("BASE = True\n", encoding="utf-8")
    git(project, "add", ".")
    result = git(project, "commit", "-m", "test: initial")
    if result.returncode != 0:
        raise RuntimeError(result.stderr)


class GitTaskTests(unittest.TestCase):
    def test_plan_does_not_create_worktree_or_lease(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            init_repository(project)
            result = run_script(
                project,
                "plan",
                "--task-id",
                "T-101",
                "--role",
                "development",
                "--allow",
                "src/api/**",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["status"], "planned")
            self.assertFalse((project / ".worktrees" / "t-101").exists())
            self.assertFalse(
                (project / ".ai-team" / "runtime" / "path-leases.json").exists()
            )

    def test_prepare_creates_isolated_branch_worktree_and_lease(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            init_repository(project)
            result = run_script(
                project,
                "prepare",
                "--task-id",
                "T-101",
                "--role",
                "development",
                "--allow",
                "src/api/**",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            worktree = Path(data["worktree"])
            self.assertTrue(worktree.is_dir())
            self.assertEqual(
                git(worktree, "branch", "--show-current").stdout.strip(),
                "agent/t-101-development",
            )
            leases = json.loads(
                (project / ".ai-team" / "runtime" / "path-leases.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertIn("T-101", leases)

    def test_overlapping_path_lease_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            init_repository(project)
            first = run_script(
                project,
                "prepare",
                "--task-id",
                "T-101",
                "--role",
                "development",
                "--allow",
                "src/api/**",
            )
            self.assertEqual(first.returncode, 0, first.stderr)
            second = run_script(
                project,
                "prepare",
                "--task-id",
                "T-102",
                "--role",
                "testing",
                "--allow",
                "src/**",
            )
            self.assertNotEqual(second.returncode, 0)
            self.assertIn("Path lease conflict", second.stderr + second.stdout)

    def test_validate_passes_in_scope_and_rejects_out_of_scope(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            init_repository(project)
            prepared = run_script(
                project,
                "prepare",
                "--task-id",
                "T-101",
                "--role",
                "development",
                "--allow",
                "src/**",
            )
            data = json.loads(prepared.stdout)
            worktree = Path(data["worktree"])
            (worktree / "src" / "feature.py").write_text("VALUE = 1\n", encoding="utf-8")
            git(worktree, "add", "src/feature.py")
            git(worktree, "commit", "-m", "ait/T-101: add feature")
            passing = run_script(
                project, "validate", "--task-id", "T-101", "--result", data["branch"]
            )
            self.assertEqual(passing.returncode, 0, passing.stderr)
            self.assertEqual(json.loads(passing.stdout)["verdict"], "PASS")

            (worktree / "docs").mkdir()
            (worktree / "docs" / "extra.md").write_text("outside\n", encoding="utf-8")
            git(worktree, "add", "docs/extra.md")
            git(worktree, "commit", "-m", "ait/T-101: add outside file")
            failing = run_script(
                project, "validate", "--task-id", "T-101", "--result", data["branch"]
            )
            self.assertEqual(failing.returncode, 2)
            report = json.loads(failing.stdout)
            self.assertEqual(report["verdict"], "REWORK")
            self.assertIn("docs/extra.md", report["violations"])


if __name__ == "__main__":
    unittest.main()

