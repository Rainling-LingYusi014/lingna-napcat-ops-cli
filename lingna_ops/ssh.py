from __future__ import annotations

import hashlib
import logging
import shlex
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    import paramiko
except ImportError:  # pragma: no cover
    paramiko = None

from .config import Config, ConfigError, validate_safe_remote_path

log = logging.getLogger(__name__)


@dataclass
class CommandResult:
    command: str
    stdout: str
    stderr: str
    code: int

    @property
    def ok(self) -> bool:
        return self.code == 0


class SSHClient:
    def __init__(self, config: Config):
        self.config = config
        self.client: Any = None

    def connect(self) -> None:
        if paramiko is None:
            raise ConfigError("缺少 paramiko：请使用 uv run --with paramiko python lingna.py ...")
        self.client = paramiko.SSHClient()
        if self.config.known_hosts:
            self.client.load_host_keys(self.config.known_hosts)
        if self.config.strict_host_key:
            self.client.set_missing_host_key_policy(paramiko.RejectPolicy())
        else:
            self.client.set_missing_host_key_policy(paramiko.WarningPolicy())
        kwargs = dict(hostname=self.config.host, port=self.config.port, username=self.config.user,
                      timeout=self.config.connect_timeout, banner_timeout=self.config.connect_timeout,
                      auth_timeout=self.config.connect_timeout)
        if self.config.key_file:
            kwargs["key_filename"] = self.config.key_file
        elif self.config.password:
            kwargs["password"] = self.config.password
        else:
            raise ConfigError("没有可用的 SSH 密钥或密码")
        self.client.connect(**kwargs)

    def close(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None

    def __enter__(self) -> "SSHClient":
        self.connect_with_retry()
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def connect_with_retry(self) -> None:
        last: Exception | None = None
        for attempt in range(max(1, self.config.retries)):
            try:
                self.connect()
                return
            except Exception as exc:
                last = exc
                self.close()
                if attempt + 1 < self.config.retries:
                    time.sleep(min(2 ** attempt, 8))
        raise RuntimeError(f"SSH 连接失败: {last}") from last

    def run(self, command: str, timeout: float | None = None) -> CommandResult:
        if self.client is None:
            raise RuntimeError("SSH 尚未连接")
        log.debug("remote command: %s", command)
        _, stdout, stderr = self.client.exec_command(command, timeout=timeout or self.config.command_timeout)
        out = stdout.read().decode("utf-8", "replace")
        err = stderr.read().decode("utf-8", "replace")
        code = stdout.channel.recv_exit_status()
        return CommandResult(command, out, err, code)

    def upload(self, local: str | Path, remote: str, mode: int = 0o600) -> CommandResult:
        if self.client is None:
            raise RuntimeError("SSH 尚未连接")
        remote = validate_safe_remote_path(remote)
        local_path = Path(local)
        if not local_path.is_file():
            raise FileNotFoundError(local_path)
        digest = hashlib.sha256(local_path.read_bytes()).hexdigest()
        tmp = f"{remote}.lingna-upload-{digest[:12]}"
        sftp = self.client.open_sftp()
        try:
            sftp.put(str(local_path), tmp)
            sftp.chmod(tmp, mode)
        finally:
            sftp.close()
        qtmp, qremote = shlex.quote(tmp), shlex.quote(remote)
        cmd = f"sha256sum {qtmp} && test \"$(sha256sum {qtmp} | awk '{{print $1}}')\" = {shlex.quote(digest)} && mv {qtmp} {qremote}"
        result = self.run(cmd)
        if not result.ok:
            self.run(f"rm -f {qtmp}")
        return result

    def download(self, remote: str, local: str | Path) -> Path:
        if self.client is None:
            raise RuntimeError("SSH 尚未连接")
        remote = validate_safe_remote_path(remote)
        local_path = Path(local)
        sftp = self.client.open_sftp()
        try:
            sftp.get(remote, str(local_path))
        finally:
            sftp.close()
        return local_path

    def service(self, name: str, action: str, apply: bool) -> CommandResult | None:
        allowed_services = {"napcat", "kizuna-manager"}
        allowed_actions = {"start", "stop", "restart", "status"}
        if name not in allowed_services or action not in allowed_actions:
            raise ValueError("不支持的服务或动作")
        cmd = f"sudo systemctl {action} {shlex.quote(name)}"
        if not apply:
            return CommandResult(cmd, "dry-run: " + cmd, "", 0)
        return self.run(cmd)

    def remote_sha256(self, remote: str) -> str:
        remote = validate_safe_remote_path(remote)
        result = self.run(f"sha256sum {shlex.quote(remote)}")
        if not result.ok:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip())
        return result.stdout.split()[0]
