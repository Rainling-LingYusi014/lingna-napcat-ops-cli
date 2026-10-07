import os
import unittest
from argparse import Namespace
from unittest.mock import patch

from lingna_ops.config import Config, ConfigError, validate_safe_remote_path


class ConfigTests(unittest.TestCase):
    def test_missing_host(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ConfigError):
                Config.from_env(Namespace(host=None, user=None, ssh_port=None, key_file=None,
                                          known_hosts=None, prompt_password=False, accept_host_key=False))

    def test_env_config_redacts_secrets(self):
        values = {"LINGNA_HOST": "example", "LINGNA_PASSWORD": "secret", "LINGNA_ONEBOT_TOKEN": "token"}
        with patch.dict(os.environ, values, clear=True):
            cfg = Config.from_env(Namespace(host=None, user=None, ssh_port=None, key_file=None,
                                            known_hosts=None, prompt_password=False, accept_host_key=False))
        self.assertEqual(cfg.host, "example")
        self.assertEqual(cfg.redacted()["password"], "***")
        self.assertEqual(cfg.redacted()["onebot_token"], "***")

    def test_unsafe_path(self):
        with self.assertRaises(ConfigError):
            validate_safe_remote_path("/tmp/../etc/passwd")


if __name__ == "__main__":
    unittest.main()
