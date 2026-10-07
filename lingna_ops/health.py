from __future__ import annotations

import json
import shlex
from dataclasses import asdict, dataclass
from typing import Any

from .config import Config
from .ssh import CommandResult, SSHClient


@dataclass
class Probe:
    name: str
    ok: bool
    detail: str = ""
    code: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _probe_command(ssh: SSHClient, name: str, command: str) -> Probe:
    result = ssh.run(command)
    detail = (result.stdout or result.stderr).strip().splitlines()
    return Probe(name, result.ok, detail[-1][:500] if detail else "", result.code)


def port_probes(ssh: SSHClient, config: Config) -> list[Probe]:
    ports = {"napcat_http": config.services.napcat_http, "napcat_ws": config.services.napcat_ws,
             "bridge": config.services.bridge, "dsh": config.services.dsh,
             "frontend": config.services.frontend, "manager": config.services.manager}
    # grep -q LISTEN：ss 无匹配时退出码为 0（假阳性），必须用 grep 反映"端口确实在监听"
    return [_probe_command(ssh, f"port:{name}", f"ss -H -ltn '( sport = :{int(port)} )' | grep -q LISTEN")
            for name, port in ports.items()]


def service_probes(ssh: SSHClient) -> list[Probe]:
    return [_probe_command(ssh, f"service:{name}", f"systemctl is-active --quiet {name}")
            for name in ("napcat", "kizuna-manager")]


def health_probes(ssh: SSHClient, config: Config) -> list[Probe]:
    bridge_url = f"http://127.0.0.1:{config.services.bridge}{config.services.bridge_health_path}"
    frontend_url = f"http://127.0.0.1:{config.services.frontend}/"
    return [
        _probe_command(ssh, "bridge:http", f"curl -fsS --max-time 8 -o /dev/null {shlex.quote(bridge_url)}"),
        _probe_command(ssh, "frontend:http", f"curl -fsS --max-time 8 -o /dev/null {shlex.quote(frontend_url)}"),
    ]


def doctor(ssh: SSHClient, config: Config) -> list[Probe]:
    return port_probes(ssh, config) + service_probes(ssh) + health_probes(ssh, config)


def status_json(probes: list[Probe]) -> str:
    return json.dumps([p.as_dict() for p in probes], ensure_ascii=False, indent=2)
