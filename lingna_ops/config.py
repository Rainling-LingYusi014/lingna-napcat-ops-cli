from __future__ import annotations

import argparse
import getpass
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    pass


def _env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    return value if value not in (None, "") else default


@dataclass(frozen=True)
class ServiceConfig:
    napcat_http: int = 3000
    napcat_ws: int = 3001
    bridge: int = 3100
    dsh: int = 10721
    frontend: int = 5173
    manager: int = 1921
    bridge_health_path: str = "/api/social/config"


@dataclass(frozen=True)
class Config:
    host: str
    user: str
    port: int = 22
    password: str | None = None
    key_file: str | None = None
    known_hosts: str | None = None
    strict_host_key: bool = True
    connect_timeout: float = 15.0
    command_timeout: float = 60.0
    retries: int = 3
    remote_project: str = "/home/ubuntu/Kizuna-main"
    remote_tmp: str = "/tmp/lingna-ops"
    services: ServiceConfig = field(default_factory=ServiceConfig)
    onebot_token: str | None = None
    owner_qq: str | None = None

    @classmethod
    def from_env(cls, args: argparse.Namespace | None = None) -> "Config":
        host = getattr(args, "host", None) or _env("LINGNA_HOST")
        user = getattr(args, "user", None) or _env("LINGNA_USER", "ubuntu")
        if not host:
            raise ConfigError("缺少服务器地址：请使用 --host 或 LINGNA_HOST")
        key_file = getattr(args, "key_file", None) or _env("LINGNA_KEY_FILE")
        password = _env("LINGNA_PASSWORD")
        if not key_file and not password and getattr(args, "prompt_password", False):
            password = getpass.getpass("SSH password: ")
        if not key_file and not password:
            raise ConfigError("缺少认证方式：请设置 LINGNA_KEY_FILE 或 LINGNA_PASSWORD")
        return cls(
            host=host,
            user=user,
            port=int(getattr(args, "ssh_port", None) or _env("LINGNA_SSH_PORT", "22")),
            password=password,
            key_file=key_file,
            known_hosts=getattr(args, "known_hosts", None) or _env("LINGNA_KNOWN_HOSTS"),
            strict_host_key=not getattr(args, "accept_host_key", False),
            connect_timeout=float(_env("LINGNA_CONNECT_TIMEOUT", "15")),
            command_timeout=float(_env("LINGNA_COMMAND_TIMEOUT", "60")),
            retries=int(_env("LINGNA_RETRIES", "3")),
            remote_project=_env("LINGNA_REMOTE_PROJECT", "/home/ubuntu/Kizuna-main") or "",
            remote_tmp=_env("LINGNA_REMOTE_TMP", "/tmp/lingna-ops") or "",
            services=ServiceConfig(
                napcat_http=int(_env("LINGNA_NAPCAT_HTTP", "3000")),
                napcat_ws=int(_env("LINGNA_NAPCAT_WS", "3001")),
                bridge=int(_env("LINGNA_BRIDGE_PORT", "3100")),
                dsh=int(_env("LINGNA_DSH_PORT", "10721")),
                frontend=int(_env("LINGNA_FRONTEND_PORT", "5173")),
                manager=int(_env("LINGNA_MANAGER_PORT", "1921")),
                bridge_health_path=_env("LINGNA_BRIDGE_HEALTH_PATH", "/api/social/config") or "/api/social/config",
            ),
            onebot_token=_env("LINGNA_ONEBOT_TOKEN"),
            owner_qq=_env("LINGNA_OWNER_QQ"),
        )

    def redacted(self) -> dict[str, Any]:
        return {"host": self.host, "user": self.user, "port": self.port, "key_file": self.key_file,
                "known_hosts": self.known_hosts, "password": "***" if self.password else None,
                "onebot_token": "***" if self.onebot_token else None,
                "remote_project": self.remote_project, "services": self.services.__dict__}


def add_connection_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host")
    parser.add_argument("--user")
    parser.add_argument("--ssh-port", type=int)
    parser.add_argument("--key-file")
    parser.add_argument("--known-hosts")
    parser.add_argument("--prompt-password", action="store_true")
    parser.add_argument("--accept-host-key", action="store_true", help="不建议：接受未知主机指纹")


def load_json(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_safe_remote_path(path: str) -> str:
    if not path or "\x00" in path or ".." in Path(path).parts:
        raise ConfigError(f"不安全的远程路径: {path!r}")
    return path
