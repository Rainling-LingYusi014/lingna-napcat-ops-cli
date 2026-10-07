import unittest
from unittest.mock import Mock, patch

from lingna_ops.config import Config
from lingna_ops.ssh import CommandResult, SSHClient


class SSHTests(unittest.TestCase):
    def test_command_result(self):
        self.assertTrue(CommandResult("true", "", "", 0).ok)
        self.assertFalse(CommandResult("false", "", "", 1).ok)

    def test_connect_requires_paramiko(self):
        cfg = Config(host="example", user="u", password="p")
        client = SSHClient(cfg)
        with patch("lingna_ops.ssh.paramiko", None):
            with self.assertRaises(Exception):
                client.connect()

    def test_service_dry_run_does_not_connect(self):
        cfg = Config(host="example", user="u", password="p")
        client = SSHClient(cfg)
        result = client.service("napcat", "restart", False)
        self.assertIsNotNone(result)
        self.assertIn("dry-run", result.stdout)


if __name__ == "__main__":
    unittest.main()
