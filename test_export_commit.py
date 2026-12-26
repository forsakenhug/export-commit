import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

from export_commit import publish


class ExportCommitTests(unittest.TestCase):
    def setUp(self):
        self.disk = tempfile.TemporaryDirectory()
        self.addCleanup(self.disk.cleanup)
        self.dir = Path(self.disk.name)
        self.target = self.dir / "plan output.json"
        self.target.write_bytes(b'{"old":true}')

    def command(self, code, *args):
        return [sys.executable, "-c", code, *args]

    def assert_files(self, expected):
        self.assertEqual(sorted(f.name for f in self.dir.iterdir()), expected)

    def test_successful_stdout_replaces_preserving_binary_bytes(self):
        self.assertEqual(publish(self.target, self.command("import sys;sys.stdout.buffer.write(b'\\x00\\r\\n')")), 0)
        self.assertEqual(self.target.read_bytes(), b'\x00\r\n')
        self.assert_files([self.target.name])

    def test_failed_stdout_cannot_publish_partial_artifact(self):
        self.assertEqual(publish(self.target, self.command("import sys;print('{');sys.exit(23)")), 23)
        self.assertEqual(self.target.read_bytes(), b'{"old":true}')
        self.assert_files([self.target.name])

    def test_file_export_failure_replays_preexisting_plan_case(self):
        cmd = self.command("from pathlib import Path;import sys;Path(sys.argv[1]).write_bytes(b'{');sys.exit(9)", "{output}")
        direct = subprocess.run([*cmd[:-1], str(self.target)], check=False)
        self.assertEqual(direct.returncode, 9)
        self.assertEqual(self.target.read_bytes(), b'{')
        self.target.write_bytes(b'{"old":true}')
        self.assertEqual(publish(self.target, cmd), 9)
        self.assertEqual(self.target.read_bytes(), b'{"old":true}')
        self.assert_files([self.target.name])

    def test_missing_destination_stays_missing_on_failure(self):
        self.target.unlink()
        self.assertEqual(publish(self.target, self.command("import sys;print('partial');sys.exit(1)")), 1)
        self.assert_files([])

    def test_successfully_publishes_file_from_output_token(self):
        cmd = self.command("from pathlib import Path;import sys;Path(sys.argv[1]).write_bytes(b'{}')", "{output}")
        self.assertEqual(publish(self.target, cmd), 0)
        self.assertEqual(self.target.read_bytes(), b"{}")
        self.assert_files([self.target.name])

    def test_empty_output_can_be_rejected(self):
        with self.assertRaisesRegex(ValueError, "empty"):
            publish(self.target, self.command("pass"), require_bytes=True)
        self.assertEqual(self.target.read_bytes(), b'{"old":true}')
        self.assert_files([self.target.name])

    def test_launch_failure_cleans_temporary(self):
        with self.assertRaises(OSError):
            publish(self.target, [str(self.dir / "not-a-program")])
        self.assertEqual(self.target.read_bytes(), b'{"old":true}')
        self.assert_files([self.target.name])

    def test_directories_are_not_replaced(self):
        existing = self.dir / "folder"
        existing.mkdir()
        with self.assertRaisesRegex(ValueError, "regular file"):
            publish(existing, self.command("print('new')"))
        self.assert_files([existing.name, self.target.name])

    def test_duplicate_output_token_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "at most once"):
            publish(self.target, self.command("pass", "{output}", "{output}"))
        self.assert_files([self.target.name])

    @unittest.skipUnless(os.name == "posix", "POSIX mode")
    def test_posix_mode_is_preserved(self):
        self.target.chmod(0o640)
        self.assertEqual(publish(self.target, self.command("print('new')")), 0)
        self.assertEqual(stat.S_IMODE(self.target.stat().st_mode), 0o640)


if __name__ == "__main__":
    unittest.main()
