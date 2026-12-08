import pathlib
from unittest import mock
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import windows_cleanup as cleanup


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
        self.assertEqual(cleanup.cache_targets(self.home), [self.config / "cache"])
        (self.config / "cache" / "history.jsonl").touch()
        self.assertEqual(cleanup.cache_targets(self.home), [])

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
        self.assertEqual(cleanup.cache_targets(self.home), [])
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
              mock.patch.object(cleanup.subprocess, "check_output", return_value="Taipei Standard Time"),
              mock.patch("builtins.input", side_effect=["n", "CONFIRM"])):
            self.assertEqual(cleanup.run(self.home, False, False, None), 0)
        batch, = (self.home / "Claude-Backups").iterdir()
        self.assertTrue((batch / "quarantine/cache").is_dir())
        self.assertFalse((self.config / "cache").exists())
        self.assertEqual(history.read_text(), "preserve")