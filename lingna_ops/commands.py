from __future__ import annotations

import json
import logging
import shlex
import time
from pathlib import Path

from .config import Config, validate_safe_remote_path
from .health import doctor
from .ssh import CommandResult, SSHClient

log = logging.getLogger(__name__)


def _apply_guard(apply: bool, action: str) -> CommandResult | None:
    if apply:
        return None
    return CommandResult(action, f"dry-run: {action}", "", 0)


def run_doctor(config: Config, as_json: bool = False) -> int:
    with SSHClient(config) as ssh:
        probes = doctor(ssh, config)
    if as_json:
        print(json.dumps([p.as_dict() for p in probes], ensure_ascii=False, indent=2))
    else:
        for probe in probes:
            print(f"{'OK' if probe.ok else 'FAIL':4} {probe.name:22} {probe.detail}")
    return 0 if all(p.ok for p in probes) else 1


def run_status(config: Config, as_json: bool = False) -> int:
    return run_doctor(config, as_json)


def run_service(config: Config, service: str, action: str, apply: bool) -> int:
    names = {"napcat": "napcat", "manager": "kizuna-manager", "bridge": "kizuna-manager", "dsh": "kizuna-manager"}
    if service == "all" and action == "start":
        actions = [("kizuna-manager", "start")]
    elif service == "all":
        actions = [("napcat", action), ("kizuna-manager", action)]
    else:
        actions = [(names.get(service, service), action)]
    code = 0
    if not apply:
        for name, verb in actions:
            print(f"dry-run: sudo systemctl {verb} {name}")
        return 0
    with SSHClient(config) as ssh:
        for name, verb in actions:
            result = ssh.service(name, verb, True)
            assert result is not None
            print(result.stdout.strip() or result.stderr.strip() or result.command)
            code = max(code, result.code)
    return code


def run_upload(config: Config, local: str, remote: str, apply: bool) -> int:
    remote = validate_safe_remote_path(remote)
    if not apply:
        print(f"dry-run: upload {local} -> {remote}")
        return 0
    with SSHClient(config) as ssh:
        result = ssh.upload(local, remote)
        print(result.stdout.strip() or result.stderr.strip())
        return result.code


def run_qr(config: Config, refresh: bool, apply: bool) -> int:
    with SSHClient(config) as ssh:
        if refresh:
            action = "sudo systemctl restart napcat"
            if not apply:
                print(f"dry-run: {action}")
                return 0
            result = ssh.run(action)
            if not result.ok:
                print(result.stderr.strip())
                return result.code
            time.sleep(20)  # 等待 NapCat 生成新二维码
        cmd = "find /opt/napcat /root/.config/QQ /home/ubuntu/.config/QQ -type f -name 'qrcode*.png' -printf '%T@ %p\\n' 2>/dev/null | sort -nr | head -1"
        result = ssh.run(cmd)
        if not result.ok:
            print(result.stderr.strip())
            return result.code
        line = result.stdout.strip().splitlines()
        if not line:
            print("未找到二维码文件（可能已登录，无需扫码）")
            return 1
        remote_path = line[0].split(" ", 1)[1]
        local_path = Path("qrcode-latest.png")
        ssh.download(remote_path, local_path)
        print(f"二维码已下载：{local_path.resolve()}（来源 {remote_path}，约 2 分钟过期，用手机 QQ 扫码授权）")
        return 0


def run_configure(config: Config, kind: str, apply: bool) -> int:
    if kind != "onebot":
        raise ValueError("当前仅支持 configure onebot")
    if not config.onebot_token:
        raise ValueError("缺少 LINGNA_ONEBOT_TOKEN，不会生成无认证配置")
    payload = {"http": {"enable": True, "host": "127.0.0.1", "port": config.services.napcat_http,
                         "token": config.onebot_token},
               "websocket": {"enable": True, "host": "127.0.0.1", "port": config.services.napcat_ws,
                              "token": config.onebot_token}}
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if not apply:
        print("dry-run: generate OneBot config (token redacted)")
        return 0
    remote = "/opt/napcat/napcat/config/onebot11.json"
    encoded = text.encode("utf-8").hex()
    with SSHClient(config) as ssh:
        cmd = f"sudo install -d -m 0750 $(dirname {shlex.quote(remote)}) && printf '%s' {shlex.quote(encoded)} | xxd -r -p | sudo tee {shlex.quote(remote)} >/dev/null && sudo chmod 0600 {shlex.quote(remote)}"
        result = ssh.run(cmd)
        print(result.stdout.strip() or result.stderr.strip())
        return result.code


def run_bootstrap(config: Config, target: str, apply: bool) -> int:
    actions = {
        "deps": "sudo apt-get update && sudo apt-get install -y curl ca-certificates",
        "services": "sudo systemctl daemon-reload && sudo systemctl enable napcat kizuna-manager",
        "all": "sudo apt-get update && sudo apt-get install -y curl ca-certificates && sudo systemctl daemon-reload && sudo systemctl enable napcat kizuna-manager",
    }
    if target not in actions:
        raise ValueError("bootstrap target 必须是 deps、services 或 all")
    action = actions[target]
    if not apply:
        print(f"dry-run: {action}")
        return 0
    with SSHClient(config) as ssh:
        result = ssh.run(action, timeout=300)
    print(result.stdout.strip() or result.stderr.strip())
    return result.code


def run_repair(config: Config, target: str, apply: bool) -> int:
    commands = {
        "napcat": "sudo systemctl restart napcat",
        "dsh": "sudo systemctl restart kizuna-manager",
        "layout": "sudo systemctl daemon-reload",
    }
    if target not in commands:
        raise ValueError("repair target 必须是 napcat、dsh 或 layout")
    action = commands[target]
    if not apply:
        print(f"dry-run: {action}")
        return 0
    with SSHClient(config) as ssh:
        result = ssh.run(action)
    print(result.stdout.strip() or result.stderr.strip())
    return result.code
