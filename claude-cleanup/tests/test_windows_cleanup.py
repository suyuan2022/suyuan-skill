import pathlib
from unittest import mock
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import windows_cleanup as cleanup
from claude_cleanup import PROTECTED


class WindowsBackupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = pathlib.Path(tmp.name)
        self.config = self.home / ".claude"
        self.config.mkdir()
        (self.config / "cache").mkdir()
        (self.home / ".claude.json").write_text("{}")

    def test_protect_nested_history(self):
        self.assertEqual(cleanup.cache_targets(self.home, PROTECTED), [self.config / "cache"])
        (self.config / "cache" / "history.jsonl").touch()
        self.assertEqual(cleanup.cache_targets(self.home, PROTECTED), [])

    def test_verified_snapshot(self):
        backup = self.home / "backup"
        cleanup.backup(self.home, backup)
        self.assertEqual(cleanup.inventory(self.home), cleanup.inventory(backup))
        self.assertTrue((backup / "manifest.json").is_file())

    @unittest.skipUnless(sys.platform == "win32", "Windows junction")
    def test_junction_target_remains_external(self):
        import _winapi
        import json
        external = self.home / "external"
        external.mkdir()
        link = self.config / "cache" / "external"
        _winapi.CreateJunction(str(external), str(link))
        self.assertEqual(cleanup.cache_targets(self.home, PROTECTED), [])
        backup = self.home / "backup"
        cleanup.backup(self.home, backup)
        manifest = json.loads((backup / "manifest.json").read_text())
        self.assertEqual(manifest[".claude/cache/external"][0], "link")
        self.assertFalse((backup / ".claude/cache/external").exists())

    def test_confirmed_cache_cleanup_in_fixture(self):
        history = self.config / "history.jsonl"
        history.write_text("preserve")
        with (mock.patch.dict(cleanup.os.environ, {"CLAUDE_CONFIG_DIR": ""}),
              mock.patch.object(cleanup.sys.stdin, "isatty", return_value=True),
              mock.patch.object(cleanup, "ensure_idle"),
              mock.patch.object(cleanup, "restrict_backup"),
              mock.patch.object(cleanup, "system_tool", side_effect=lambda name: name),
              mock.patch.object(cleanup.subprocess, "check_output", return_value="Taipei Standard Time"),
              mock.patch("builtins.input", side_effect=["n", "CONFIRM"])):
            self.assertEqual(cleanup.run(self.home, False, False, None, PROTECTED), 0)
        batch, = (self.home / "Claude-Backups").iterdir()
        self.assertTrue((batch / "quarantine/cache").is_dir())
        self.assertFalse((self.config / "cache").exists())
        self.assertEqual(history.read_text(), "preserve")
    def test_failed_copy_never_publishes_backup(self):
        final = self.home / "backup"
        with mock.patch.object(cleanup.shutil, "copy2", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                cleanup.backup(self.home, final)
        self.assertFalse(final.exists())
        self.assertTrue((self.home / "backup.partial").is_dir())
        self.assertTrue((self.config / "cache").is_dir())

    def test_skip_cache_containing_repository(self):
        (self.config / "cache" / ".git").mkdir()
        self.assertEqual(cleanup.cache_targets(self.home, PROTECTED), [])

    def test_skip_directory_named_stats_file(self):
        (self.config / "stats-cache.json").mkdir()
        self.assertEqual(cleanup.cache_targets(self.home, PROTECTED), [self.config / "cache"])

    def test_cancel_creates_no_backup(self):
        with (mock.patch.dict(cleanup.os.environ, {"CLAUDE_CONFIG_DIR": ""}),
              mock.patch.object(cleanup.sys.stdin, "isatty", return_value=True),
              mock.patch.object(cleanup, "system_tool", side_effect=lambda name: name),
              mock.patch.object(cleanup.subprocess, "check_output", return_value="Taipei Standard Time"),
              mock.patch("builtins.input", side_effect=["n", "cancel"])):
            self.assertEqual(cleanup.run(self.home, False, False, None, PROTECTED), 1)
        self.assertFalse((self.home / "Claude-Backups").exists())
        self.assertTrue((self.config / "cache").exists())

    def test_invalid_backup_parent_fails_before_confirmation(self):
        (self.home / "Claude-Backups").touch()
        with self.assertRaises(ValueError):
            cleanup.run(self.home, True, False, None, PROTECTED)

    @unittest.skipUnless(sys.platform == "win32", "Windows junction")
    def test_dangling_root_rejected_by_audit(self):
        import _winapi
        other = self.home / "other"
        other.mkdir()
        self.config.rename(self.home / "original")
        _winapi.CreateJunction(str(other), str(self.config))
        other.rmdir()
        with self.assertRaises(ValueError):
            cleanup.cache_targets(self.home, PROTECTED)

    def test_missing_cli_fails_before_backup(self):
        with (mock.patch.dict(cleanup.os.environ, {"CLAUDE_CONFIG_DIR": ""}),
              mock.patch.object(cleanup.sys.stdin, "isatty", return_value=True),
              mock.patch.object(cleanup, "system_tool", side_effect=lambda name: name),
              mock.patch.object(cleanup.subprocess, "check_output", return_value="Taipei Standard Time"),
              mock.patch("builtins.input", return_value="y")):
            with self.assertRaises(FileNotFoundError):
                cleanup.run(self.home, False, False, mock.Mock(side_effect=FileNotFoundError), PROTECTED)
        self.assertFalse((self.home / "Claude-Backups").exists())

    def test_changed_source_fails_before_publication(self):
        genuine_copy = cleanup.shutil.copy2

        def change_after_copy(source, target, **kwargs):
            genuine_copy(source, target, **kwargs)
            source.write_text("changed")

        with mock.patch.object(cleanup.shutil, "copy2", side_effect=change_after_copy):
            with self.assertRaises(RuntimeError):
                cleanup.backup(self.home, self.home / "backup")
        self.assertFalse((self.home / "backup").exists())

    @unittest.skipUnless(sys.platform == "win32", "Windows ACL")
    def test_private_acl_before_credentials_are_copied(self):
        import subprocess
        backup = self.home / "backup"
        cleanup.backup(self.home, backup)
        script = (
            "$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;"
            "$dir=[IO.Directory]::GetAccessControl($env:BACKUP_ACL_TEST);"
            "if (!$dir.AreAccessRulesProtected) {exit 1};"
            "$file=[IO.File]::GetAccessControl([IO.Path]::Combine($env:BACKUP_ACL_TEST, '.claude.json'));"
            "$rules=@($file.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]));"
            "if (!$rules.Count -or @($rules | Where-Object {$_.IdentityReference.Value -ne $sid}).Count) {exit 2}"
        )
        subprocess.run([cleanup.system_tool(r"WindowsPowerShell\v1.0\powershell.exe"), "-NoProfile",
                        "-Command", script], env={**cleanup.os.environ, "BACKUP_ACL_TEST": str(backup)}, check=True)

    def test_busy_process_message_includes_pid(self):
        with mock.patch.object(cleanup, "process_report", return_value="claude.exe PID=100"):
            with self.assertRaisesRegex(RuntimeError, "PID=100"):
                cleanup.ensure_idle()
