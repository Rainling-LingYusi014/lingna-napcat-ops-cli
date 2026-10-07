import unittest
from unittest.mock import Mock

from lingna_ops.config import Config, ServiceConfig
from lingna_ops.health import doctor
from lingna_ops.ssh import CommandResult


class HealthTests(unittest.TestCase):
    def test_doctor_collects_probes(self):
        cfg = Config(host="example", user="u", password="p", services=ServiceConfig())
        ssh = Mock()
        ssh.run.side_effect = lambda command, **kwargs: CommandResult(command, "", "", 0)
        probes = doctor(ssh, cfg)
        self.assertEqual(len(probes), 10)
        self.assertTrue(all(item.ok for item in probes))

    def test_failed_probe_is_not_healthy(self):
        cfg = Config(host="example", user="u", password="p", services=ServiceConfig())
        ssh = Mock()
        ssh.run.side_effect = lambda command, **kwargs: CommandResult(command, "", "bad", 1)
        probes = doctor(ssh, cfg)
        self.assertTrue(any(not item.ok for item in probes))


if __name__ == "__main__":
    unittest.main()
