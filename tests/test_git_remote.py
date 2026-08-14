from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import importlib.util
from pathlib import Path
from unittest import mock


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "codex-agent-team" / "scripts" / "git_remote.py"


def load_script_module():
    spec = importlib.util.spec_from_file_location("git_remote_under_test", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load git_remote.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_script(project: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--path", str(project), *extra],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def git(project: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.stdout.strip()


def init_repository(project: Path, content: str = "# Test\n") -> str:
    git(project, "init", "-b", "main")
    git(project, "config", "user.name", "Test User")
    git(project, "config", "user.email", "test@example.invalid")
    (project / ".gitignore").write_text(".worktrees/\n.env\n", encoding="utf-8")
    (project / "README.md").write_text(content, encoding="utf-8")
    git(project, "add", ".")
    git(project, "commit", "-m", "test: initial")
    return git(project, "rev-parse", "HEAD")


def init_bare(remote: Path) -> None:
    remote.mkdir()
    git(remote, "init", "--bare", "--initial-branch=main")


class GitRemoteTests(unittest.TestCase):
    def test_plan_is_read_only_for_non_repository(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            result = run_script(
                project,
                "plan",
                "--remote-url",
                "https://github.com/example/project.git",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertFalse(data["repository"])
            self.assertFalse(data["mutated"])
            self.assertFalse((project / ".git").exists())

    def test_plan_does_not_refresh_git_index(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            init_repository(project)
            index = project / ".git" / "index"
            before_bytes = index.read_bytes()
            before_time = index.stat().st_mtime_ns
            result = run_script(project, "plan")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(index.read_bytes(), before_bytes)
            self.assertEqual(index.stat().st_mtime_ns, before_time)

    def test_init_requires_confirmation_and_does_not_commit(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            denied = run_script(project, "init")
            self.assertNotEqual(denied.returncode, 0)
            self.assertFalse((project / ".git").exists())

            allowed = run_script(project, "init", "--confirm")
            self.assertEqual(allowed.returncode, 0, allowed.stderr)
            data = json.loads(allowed.stdout)
            self.assertFalse(data["committed"])
            head = subprocess.run(
                ["git", "rev-parse", "--verify", "HEAD"],
                cwd=project,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(head.returncode, 0)

    def test_connect_requires_confirmation_and_rejects_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            init_repository(project)
            denied = run_script(
                project,
                "connect",
                "--remote-url",
                "https://github.com/example/project.git",
            )
            self.assertNotEqual(denied.returncode, 0)
            self.assertEqual(git(project, "remote"), "")

            unsafe = run_script(
                project,
                "connect",
                "--remote-url",
                "https://user:token@github.com/example/project.git",
                "--confirm",
            )
            self.assertNotEqual(unsafe.returncode, 0)
            self.assertNotIn("token@", unsafe.stderr)

            query_secret = run_script(
                project,
                "connect",
                "--remote-url",
                "https://github.com/example/project.git?token=secret-value",
                "--confirm",
            )
            self.assertNotEqual(query_secret.returncode, 0)
            self.assertNotIn("secret-value", query_secret.stderr)
            self.assertEqual(git(project, "remote"), "")

    def test_inspect_empty_remote_without_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            remote = root / "remote.git"
            project.mkdir()
            init_bare(remote)
            result = run_script(
                project, "inspect-remote", "--remote-url", str(remote)
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertTrue(data["empty"])
            self.assertFalse(data["mutated"])

    def test_connect_and_first_push_verify_exact_commit(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            remote = root / "remote.git"
            project.mkdir()
            head = init_repository(project)
            init_bare(remote)

            connected = run_script(
                project,
                "connect",
                "--remote-url",
                str(remote),
                "--confirm",
            )
            self.assertEqual(connected.returncode, 0, connected.stderr)
            pushed = run_script(project, "first-push", "--confirm")
            self.assertEqual(pushed.returncode, 0, pushed.stderr)
            data = json.loads(pushed.stdout)
            self.assertTrue(data["verified"])
            self.assertEqual(data["commit"], head)
            self.assertEqual(git(remote, "rev-parse", "refs/heads/main"), head)

    def test_matching_remote_sets_upstream_tracking(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            remote = root / "remote.git"
            project.mkdir()
            head = init_repository(project)
            init_bare(remote)
            git(project, "remote", "add", "origin", str(remote))
            git(project, "push", "origin", "main")
            self.assertNotEqual(
                subprocess.run(
                    ["git", "rev-parse", "--abbrev-ref", "@{upstream}"],
                    cwd=project,
                    check=False,
                    capture_output=True,
                    text=True,
                ).returncode,
                0,
            )

            result = run_script(project, "first-push", "--confirm")
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["status"], "tracking_confirmed")
            self.assertEqual(data["commit"], head)
            self.assertEqual(git(project, "rev-parse", "--abbrev-ref", "@{upstream}"), "origin/main")

    def test_first_push_refuses_dirty_worktree(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            remote = root / "remote.git"
            project.mkdir()
            init_repository(project)
            init_bare(remote)
            git(project, "remote", "add", "origin", str(remote))
            (project / "README.md").write_text("dirty\n", encoding="utf-8")
            result = run_script(project, "first-push", "--confirm")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must be clean", result.stderr)
            refs = subprocess.run(
                ["git", "show-ref"],
                cwd=remote,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(refs.returncode, 1)
            self.assertEqual(refs.stdout, "")

    def test_first_push_refuses_tracked_sensitive_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            remote = root / "remote.git"
            project.mkdir()
            init_repository(project)
            init_bare(remote)
            (project / ".env").write_text("EXAMPLE_ONLY=value\n", encoding="utf-8")
            git(project, "add", "--force", ".env")
            git(project, "commit", "-m", "test: tracked sensitive file")
            git(project, "remote", "add", "origin", str(remote))

            result = run_script(project, "first-push", "--confirm")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Potential sensitive files are tracked", result.stderr)
            self.assertIn(".env", result.stderr)
            refs = subprocess.run(
                ["git", "show-ref"],
                cwd=remote,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(refs.returncode, 1)

    def test_first_push_refuses_unrelated_remote_history(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            remote = root / "remote.git"
            seed = root / "seed"
            project = root / "project"
            seed.mkdir()
            project.mkdir()
            init_bare(remote)
            init_repository(seed, "seed\n")
            git(seed, "remote", "add", "origin", str(remote))
            git(seed, "push", "origin", "main")
            remote_head = git(remote, "rev-parse", "refs/heads/main")

            init_repository(project, "different\n")
            git(project, "remote", "add", "origin", str(remote))
            result = run_script(project, "first-push", "--confirm")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("does not exactly match", result.stderr)
            self.assertEqual(git(remote, "rev-parse", "refs/heads/main"), remote_head)

    def test_connect_refuses_to_replace_existing_remote(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            first = root / "first.git"
            second = root / "second.git"
            project.mkdir()
            init_repository(project)
            init_bare(first)
            init_bare(second)
            git(project, "remote", "add", "origin", str(first))
            result = run_script(
                project,
                "connect",
                "--remote-url",
                str(second),
                "--confirm",
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("refusing to replace", result.stderr)
            self.assertEqual(git(project, "remote", "get-url", "origin"), str(first))

    def test_first_push_refuses_distinct_push_url(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            approved = root / "approved.git"
            unexpected = root / "unexpected.git"
            project.mkdir()
            head = init_repository(project)
            init_bare(approved)
            init_bare(unexpected)
            git(project, "remote", "add", "origin", str(approved))
            git(project, "push", str(approved), f"{head}:refs/heads/main")
            git(project, "remote", "set-url", "--add", "--push", "origin", str(unexpected))

            result = run_script(project, "first-push", "--confirm")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("fetch and push targets differ", result.stderr)
            refs = subprocess.run(
                ["git", "show-ref"],
                cwd=unexpected,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(refs.returncode, 1)

    def test_first_push_refuses_push_instead_of_rewrite(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            approved = root / "approved.git"
            unexpected = root / "unexpected.git"
            project.mkdir()
            head = init_repository(project)
            init_bare(approved)
            init_bare(unexpected)
            approved_url = approved.as_uri()
            unexpected_url = unexpected.as_uri()
            git(project, "remote", "add", "origin", approved_url)
            git(project, "push", approved_url, f"{head}:refs/heads/main")
            git(
                project,
                "config",
                f"url.{unexpected_url}.pushInsteadOf",
                approved_url,
            )

            result = run_script(project, "first-push", "--confirm")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("fetch and push targets differ", result.stderr)
            refs = subprocess.run(
                ["git", "show-ref"],
                cwd=unexpected,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(refs.returncode, 1)

    def test_first_push_refuses_instead_of_rewrite(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            approved = root / "approved.git"
            unexpected = root / "unexpected.git"
            project.mkdir()
            head = init_repository(project)
            init_bare(approved)
            init_bare(unexpected)
            approved_url = approved.as_uri()
            unexpected_url = unexpected.as_uri()
            git(project, "remote", "add", "origin", approved_url)
            git(project, "push", approved_url, f"{head}:refs/heads/main")
            git(project, "config", f"url.{unexpected_url}.insteadOf", approved_url)

            result = run_script(project, "first-push", "--confirm")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("raw/effective fetch and push targets differ", result.stderr)
            refs = subprocess.run(
                ["git", "show-ref"],
                cwd=unexpected,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(refs.returncode, 1)

    def test_connect_rolls_back_rewritten_remote(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            approved = root / "approved.git"
            unexpected = root / "unexpected.git"
            project.mkdir()
            init_repository(project)
            init_bare(approved)
            init_bare(unexpected)
            approved_url = approved.as_uri()
            unexpected_url = unexpected.as_uri()
            git(project, "config", f"url.{unexpected_url}.insteadOf", approved_url)

            result = run_script(
                project,
                "connect",
                "--remote-url",
                approved_url,
                "--confirm",
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("connection rolled back", result.stderr)
            self.assertEqual(git(project, "remote"), "")

    def test_first_push_uses_captured_commit_refspec(self) -> None:
        module = load_script_module()
        args = type("Args", (), {"remote_name": "origin", "confirm": True, "timeout": 30})()
        calls: list[tuple[str, ...]] = []

        def fake_require(_git, _root, *git_args, **_kwargs):
            calls.append(tuple(git_args))
            if git_args[:2] == ("rev-parse", "--verify"):
                return "a" * 40
            if git_args[:1] == ("ls-files",):
                return ""
            return ""

        verified_ref = {"commit": "a" * 40, "ref": "refs/heads/main"}
        with (
            mock.patch.object(module, "repository_root", return_value=Path("/repo")),
            mock.patch.object(module, "current_branch", return_value="main"),
            mock.patch.object(module, "require_single_write_target", return_value="https://example.invalid/repo.git"),
            mock.patch.object(module, "remote_refs", side_effect=[[], [verified_ref]]),
            mock.patch.object(module, "require_git", side_effect=fake_require),
        ):
            result = module.first_push(Path("/repo"), "git", args)

        self.assertTrue(result["verified"])
        push_calls = [call for call in calls if "push" in call]
        self.assertEqual(len(push_calls), 1)
        self.assertIn(f"{'a' * 40}:refs/heads/main", push_calls[0])

    def test_branch_move_after_push_does_not_update_tracking(self) -> None:
        module = load_script_module()
        args = type("Args", (), {"remote_name": "origin", "confirm": True, "timeout": 30})()
        calls: list[tuple[str, ...]] = []
        captured = "a" * 40
        moved = "b" * 40

        def fake_require(_git, _root, *git_args, **_kwargs):
            calls.append(tuple(git_args))
            if git_args == ("rev-parse", "--verify", "HEAD"):
                return captured
            if git_args == ("rev-parse", "--verify", "refs/heads/main"):
                return moved
            if git_args[:1] == ("ls-files",):
                return ""
            return ""

        verified_ref = {"commit": captured, "ref": "refs/heads/main"}
        with (
            mock.patch.object(module, "repository_root", return_value=Path("/repo")),
            mock.patch.object(module, "current_branch", return_value="main"),
            mock.patch.object(module, "require_single_write_target", return_value="https://example.invalid/repo.git"),
            mock.patch.object(module, "remote_refs", side_effect=[[], [verified_ref]]),
            mock.patch.object(module, "require_git", side_effect=fake_require),
        ):
            with self.assertRaisesRegex(SystemExit, "local branch main moved"):
                module.first_push(Path("/repo"), "git", args)

        self.assertFalse(any(call[:1] == ("update-ref",) for call in calls))
        self.assertFalse(any(call[:1] == ("branch",) for call in calls))

    def test_unreachable_remote_preserves_local_commit(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            missing = root / "missing.git"
            project.mkdir()
            head = init_repository(project)
            git(project, "remote", "add", "origin", str(missing))
            result = run_script(project, "first-push", "--confirm")
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(git(project, "rev-parse", "HEAD"), head)
            self.assertEqual(git(project, "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
