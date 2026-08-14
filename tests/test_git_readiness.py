from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "codex-agent-team" / "scripts" / "git_readiness.py"


def run_script(project: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--path", str(project), "--json", *extra],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def git(project: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def init_repository(project: Path) -> None:
    git(project, "init", "-b", "main")
    git(project, "config", "user.name", "Test User")
    git(project, "config", "user.email", "test@example.invalid")
    (project / ".gitignore").write_text(".worktrees/\n.env\n", encoding="utf-8")
    (project / "README.md").write_text("# Test\n", encoding="utf-8")
    git(project, "add", ".")
    git(project, "commit", "-m", "test: initial")


class GitReadinessTests(unittest.TestCase):
    def test_non_repository(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            result = run_script(Path(temp_dir))
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["readiness"], "NOT_REPOSITORY")
            self.assertFalse(data["repository"])

    def test_clean_local_repository(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            init_repository(project)
            result = run_script(project)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["readiness"], "READY_LOCAL")
            self.assertEqual(data["working_tree"], "clean")
            self.assertTrue(data["worktrees_ignored"])

    def test_dirty_and_sensitive_worktree(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            init_repository(project)
            (project / "README.md").write_text("changed\n", encoding="utf-8")
            (project / "secret.pem").write_text("not-a-real-key\n", encoding="utf-8")
            result = run_script(project)
            data = json.loads(result.stdout)
            self.assertEqual(data["readiness"], "SENSITIVE_FILES_REVIEW")
            self.assertEqual(data["working_tree"], "dirty")
            self.assertIn("secret.pem", data["sensitive_candidates"])

    def test_remote_credentials_are_redacted_in_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            init_repository(project)
            git(
                project,
                "remote",
                "add",
                "origin",
                "https://user:secret-token@github.com/example/project.git?token=leak",
            )
            result = run_script(project, "--write-state")
            self.assertEqual(result.returncode, 0, result.stderr)
            state = (project / ".ai-team" / "git.md").read_text(encoding="utf-8")
            self.assertIn("https://github.com/example/project.git", state)
            self.assertNotIn("secret-token", state)
            self.assertNotIn("token=leak", state)

    def test_missing_git_executable(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            result = run_script(Path(temp_dir), "--git", "missing-git-executable")
            data = json.loads(result.stdout)
            self.assertEqual(data["readiness"], "GIT_UNAVAILABLE")
            self.assertFalse(data["git_available"])


if __name__ == "__main__":
    unittest.main()

