from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "codex-agent-team" / "scripts" / "init_team.py"
MANAGED_FILES = {
    "config.yaml",
    "charter.md",
    "tasks.md",
    "status.md",
    "decisions.md",
    "git.md",
    "quality.md",
}


def run_initializer(project: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--path", str(project)],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class InitTeamTests(unittest.TestCase):
    def test_empty_project_creates_expected_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            result = run_initializer(project)
            self.assertEqual(result.returncode, 0, result.stderr)
            team_root = project / ".ai-team"
            self.assertEqual(
                {path.name for path in team_root.iterdir() if path.is_file()},
                MANAGED_FILES,
            )
            self.assertTrue((team_root / "handoffs").is_dir())
            self.assertTrue((team_root / "reports").is_dir())

    def test_repeated_run_preserves_existing_content(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            first = run_initializer(project)
            self.assertEqual(first.returncode, 0, first.stderr)
            charter = project / ".ai-team" / "charter.md"
            charter.write_text("user-owned state\n", encoding="utf-8")

            second = run_initializer(project)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(charter.read_text(encoding="utf-8"), "user-owned state\n")
            self.assertIn("Preserved:", second.stdout)

    def test_nonexistent_project_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            missing = Path(temp_dir) / "missing"
            result = run_initializer(missing)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(missing.exists())

    def test_managed_file_directory_is_rejected_before_other_writes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            team_root = project / ".ai-team"
            (team_root / "charter.md").mkdir(parents=True)

            result = run_initializer(project)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((team_root / "config.yaml").exists())
            self.assertIn("not a regular file", result.stderr + result.stdout)

    def test_linked_managed_file_is_rejected_when_supported(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir) / "project"
            outside = Path(temp_dir) / "outside.md"
            project.mkdir()
            outside.write_text("outside\n", encoding="utf-8")
            team_root = project / ".ai-team"
            team_root.mkdir()
            linked = team_root / "charter.md"
            try:
                linked.symlink_to(outside)
            except OSError as error:
                self.skipTest(f"File symlinks unavailable: {error}")

            result = run_initializer(project)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(outside.read_text(encoding="utf-8"), "outside\n")
            self.assertIn("Refusing linked managed path", result.stderr + result.stdout)


if __name__ == "__main__":
    unittest.main()
