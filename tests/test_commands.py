import unittest
from unittest.mock import patch

from lingna_ops.commands import run_bootstrap, run_configure, run_repair, run_service, run_upload
from lingna_ops.config import Config


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.cfg = Config(host="example", user="u", password="p", onebot_token="token")

    def test_mutating_commands_are_dry_run_by_default(self):
        self.assertEqual(run_service(self.cfg, "napcat", "restart", False), 0)
        self.assertEqual(run_bootstrap(self.cfg, "services", False), 0)
        self.assertEqual(run_repair(self.cfg, "napcat", False), 0)
        self.assertEqual(run_configure(self.cfg, "onebot", False), 0)

    def test_upload_dry_run(self):
        self.assertEqual(run_upload(self.cfg, "missing-file", "/tmp/file", False), 0)

    @patch("lingna_ops.commands.SSHClient")
    def test_apply_calls_ssh(self, client):
        ssh = client.return_value.__enter__.return_value
        ssh.service.return_value = type("R", (), {"stdout": "ok", "stderr": "", "command": "", "code": 0})()
        self.assertEqual(run_service(self.cfg, "napcat", "restart", True), 0)
        ssh.service.assert_called_once_with("napcat", "restart", True)


if __name__ == "__main__":
    unittest.main()
