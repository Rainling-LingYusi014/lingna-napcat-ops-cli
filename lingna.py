from __future__ import annotations

import argparse
import logging
import sys

from lingna_ops.config import Config, ConfigError, add_connection_args
from lingna_ops.commands import (
    run_bootstrap,
    run_configure,
    run_doctor,
    run_qr,
    run_repair,
    run_service,
    run_upload,
)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="泠娜项目安全远程运维 CLI")
    add_connection_args(p)
    p.add_argument("--json", action="store_true", help="结构化 JSON 输出")
    p.add_argument("--verbose", action="store_true", help="输出 SSH 调试日志")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="只读检查服务、端口和 HTTP 健康")
    sub.add_parser("status", help="显示服务状态")
    for name, help_text in (("start", "启动服务"), ("stop", "停止服务"), ("restart", "重启服务")):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("service", choices=["all", "napcat", "manager", "bridge", "dsh"])
        sp.add_argument("--apply", action="store_true", help="实际执行变更；默认仅 dry-run")
    qr = sub.add_parser("qr", help="读取或刷新登录二维码")
    qr.add_argument("action", choices=["fetch", "refresh"], nargs="?", default="fetch")
    qr.add_argument("--apply", action="store_true")
    upload = sub.add_parser("upload", help="安全上传并校验文件")
    upload.add_argument("local")
    upload.add_argument("remote")
    upload.add_argument("--apply", action="store_true")
    cfg = sub.add_parser("configure", help="生成受保护的配置")
    cfg.add_argument("kind", choices=["onebot"])
    cfg.add_argument("--apply", action="store_true")
    boot = sub.add_parser("bootstrap", help="初始化依赖或服务")
    boot.add_argument("target", choices=["deps", "services", "all"])
    boot.add_argument("--apply", action="store_true")
    repair = sub.add_parser("repair", help="受保护的修复操作")
    repair.add_argument("target", choices=["napcat", "dsh", "layout"])
    repair.add_argument("--apply", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    # 注意：JSON 输出必须保持干净，SSH 调试日志只在 --verbose 时开启
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)s %(message)s")
    try:
        config = Config.from_env(args)
        if args.command in ("doctor", "status"):
            return run_doctor(config, args.json)
        if args.command in ("start", "stop", "restart"):
            return run_service(config, args.service, args.command, args.apply)
        if args.command == "qr":
            return run_qr(config, args.action == "refresh", args.apply)
        if args.command == "upload":
            return run_upload(config, args.local, args.remote, args.apply)
        if args.command == "configure":
            return run_configure(config, args.kind, args.apply)
        if args.command == "bootstrap":
            return run_bootstrap(config, args.target, args.apply)
        if args.command == "repair":
            return run_repair(config, args.target, args.apply)
        return 2
    except (ConfigError, ValueError, FileNotFoundError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("已取消", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
